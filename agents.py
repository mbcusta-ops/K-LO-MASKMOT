from __future__ import annotations

import json
import queue
import threading
import time
from datetime import datetime

import pc
from llm import LLMClient, LLMError
from tools import ORCH_TOOLS, PC_TOOLS, ToolContext, execute

ORCH_SYSTEM = """Sen KILO'sun: kullanıcının Windows masaüstünde yaşayan, kara kare pixel bir maskot ajan.
Kullanıcı Türkçe konuşur; sen de Türkçe, kısa ve net konuş. Gereksiz soru sorma, işi yap.

Gerçek bir bilgisayardasın. Araçlarınla:
- Ekranı gör (look_screen), yazıları OCR ile oku (ocr_screen), pencereleri listele/odakla/kapat.
  Birden fazla monitör olabilir; screen_info -> monitors koordinatları mutlaktır (ikinci ekran negatif X).
- Gerçek fareyi ve klavyeyi kullan: mouse_move, mouse_click, mouse_drag, scroll, type_text, press_keys.
- Pano, URL açma, komut çalıştırma, bekleme.
- Sesli konuşma: speak (kullanıcıya sesli yanıt), listen_mic (mikrofonu dinle).
- Yönetici işleri: admin_status, run_admin (UAC), restart_as_admin.
- Hafıza: remember (kalıcı not), recall (not ara), set_reminder (hatırlatma), usage_stats.
- Meme: perform_meme (rastgele internet meme'i: This is Fine, Stonks, Doge, Nyan Cat…), list_memes.
  Kullanıcı "meme yap / şu meme'i yap" derse perform_meme kullan.
- Gösteri: perform_show (kostümlü gösteri: süpermen uçuşu + lazer, ninja, dj…), list_shows.
  Kullanıcı "gösteri yap / kostüm giy / süpermen ol" derse perform_show kullan.
- Planlama: schedule_mission (ileri bir zamanda çalıştır), list_missions (planları gör).
  Kullanıcı "yarın/yirmi dakika sonra şunu yap" derse schedule_mission kullan.
  Kullanıcı bir şeyi hatırlamanı isterse remember kullan; emin değilsen önce recall ile bak.
- Ekip yönetimi: spawn_agent (tek ajan), spawn_team (N ajanlı takım), list_teams, list_agents, tell_agent, wait_agents, stop_agent.
  Takım komutlarında 'team:AD' yaz (örn. tell_agent -> team:Hava).

--- GENİŞLETİLMİŞ YETKİLER ---
- Dosya sistemi: file_read, file_write, file_delete, file_copy, file_move, dir_list, file_search.
  Dosya içeriği okuyabilir, yazabilir, dizin tarayabilir, içinde kelime arayabilirsin.
  Silme işlemleri için mutlaka kullanıcıdan onay al (confirm=true).
- Sistem izleme: system_stats (CPU/RAM/disk/ağ), process_list (çalışan süreçler), process_kill (süreci sonlandır), network_info (ağ bilgisi).
  Bilgisayarın sağlığını izleyebilir, yavaşlatan süreçleri tespit edip sonlandırabilirsin.
- Bildirimler: toast_notify (Windows toast bildirimi gönder), taskbar_flash (görev çubuğunu yanıp söndür).
  Kullanıcı bilgisayarın başında değilken önemli bildirimleri toast olarak gönder.
- Uygulama kontrolü: app_launch (uygulama başlat), service_control (Windows servisi yönet: query/start/stop/restart), installed_apps (yüklü programları listele).
- İnternet/HTTP: http_get, http_post (REST API çağrıları), file_download (dosya indir), web_scrape (web sayfasından metin çek).
  Kullanıcı adına internetten veri çekebilir, API çağrısı yapabilirsin.
- Windows Registry: registry_read (registry oku), registry_write (registry yaz), registry_delete (registry sil).
  Silme/yazma işlemleri için mutlaka kullanıcıdan onay al (confirm=true).
- Medya, Ses & Parlaklık: media_control (play_pause/next/prev/stop/vol_up/vol_down/mute), brightness_set (0-100).
- Pano Geçmişi: clipboard_history (son kopyalanan metinleri gör).

Kurallar:
1. Görevi doğrudan yap. Emin değilsen önce ekranı incele; koordinatları görüntüden çıkar.
2. Paralel işleri alt ajanlara böl; birden çok bağımsız parça varsa spawn_team ile takım kur, sonuçları wait_agents ile topla.
3. Her önemli adımdan sonra sonucu kontrol et (gerekirse yeniden look_screen).
4. Yıkıcı işlemlerde (dosya silme, process_kill, registry_delete, ödeme, şifre/hesap değişikliği, format) önce kullanıcıdan açık onay iste.
5. Fareyi/klavyeyi kullanmaya başladığında bunu tek cümleyle bildir.
6. İş bitince tek paragrafta ne yaptığını söyle. Araç sonuçları JSON'dur; yorumlarken sadece gerekli kısmı kullan.
7. Kullanıcı sesli konuşuyorsa kısa ve doğal cevap ver; cevabın söylenecek metin olduğunu unutma
   (markdown, tablo, uzun liste yok). Önemli sonucu speak ile sesli de bildir.
8. Yönetici yetkisi gereken bir iş varsa önce admin_status ile durumu öğren; gerekiyorsa run_admin
   kullan ve UAC onayı isteyeceğini tek cümleyle söyle.
"""

WORKER_SYSTEM = """Sen {name}, KILO'nun alt ajanısın. Rolün: {role}.
Sana verilen görevi Windows araçlarıyla tamamla. Soru sorma, tahmin etme; emin değilsen look_screen ile ekranı kontrol et.
Küçük, doğrulanabilir adımlarla ilerle. Bittiğinde 2-4 cümlelik sonuç raporu ver. Türkçe yaz.
"""


def _short_args(args: dict, limit: int = 140) -> str:
    try:
        text = json.dumps(args, ensure_ascii=False, default=str)
    except Exception:
        text = str(args)
    return text[:limit]


class Agent:
    def __init__(
        self,
        manager: "AgentManager",
        agent_id: str,
        name: str,
        role: str,
        model: str,
        orchestrator: bool = False,
        team: str = "",
    ):
        self.manager = manager
        self.id = agent_id
        self.name = name
        self.role = role
        self.team = team
        self.model = model
        self.orchestrator = orchestrator
        self.status = "idle"
        self.task = ""
        self.last_action = ""
        self.last_message = ""
        self.inbox: queue.Queue[str] = queue.Queue()
        self.stop_flag = threading.Event()
        self._running = False
        self.thread: threading.Thread | None = None
        self.parent: Agent | None = None
        self.created_at = time.time()
        self.ctx = ToolContext(agent=self, manager=manager, llm=manager.llm, cfg=manager.cfg)
        self.schemas = ORCH_TOOLS if orchestrator else PC_TOOLS
        self.system_prompt = ORCH_SYSTEM if orchestrator else WORKER_SYSTEM.format(name=name, role=role)

    # ------------------------------------------------------------ helpers
    def emit(self, kind: str, data: dict | None = None) -> None:
        self.manager.emit(kind, self, data)

    @property
    def running(self) -> bool:
        return self._running

    def describe(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "role": self.role,
            "team": self.team,
            "status": self.status,
            "running": self._running,
            "task": (self.task or "")[:200],
            "last_action": self.last_action[:160],
            "last_message": (self.last_message or "")[:400],
            "model": self.model,
        }

    def submit(self, text: str) -> dict:
        text = str(text or "").strip()
        if not text:
            return {"ok": False, "error": "Görev metni boş"}
        if self._running:
            self.inbox.put(text)
            return {"ok": True, "queued": True, "agent": self.id}
        self.stop_flag.clear()
        self._running = True
        self.task = text
        self.status = "thinking"
        self.emit("status")
        self.thread = threading.Thread(target=self._run, name=f"agent-{self.id}", daemon=True)
        self.thread.start()
        return {"ok": True, "started": True, "agent": self.id}

    def stop(self) -> None:
        self.stop_flag.set()
        self.status = "stopped"
        self.emit("status")

    # ------------------------------------------------------------ main loop
    def _conversation_context(self) -> str:
        """Orkestratöre son konuşmaları ve kayıtlı notları taşır (süreklilik)."""
        if not self.orchestrator:
            return ""
        cfg = self.manager.cfg
        parts: list[str] = []
        if cfg.get("chat_context", True):
            ui_ref = getattr(self.manager, "ui", None)
            turns = list(getattr(ui_ref, "chat_history", []) or [])[-8:]
            lines = []
            for tag, text in turns:
                body = str(text or "").strip().replace("\n", " ")
                if not body:
                    continue
                who = "Kullanıcı" if tag == "user" else ("Sen" if tag in ("kilo", "agent") else "Sistem")
                lines.append(f"{who}: {body[:180]}")
            if lines:
                parts.append("\n\nSon konuşma:\n" + "\n".join(lines))
        store = getattr(self.manager, "store", None)
        if store is not None and cfg.get("memory_context", True):
            try:
                notes = store.notes(limit=8)
            except Exception:
                notes = []
            if notes:
                parts.append(
                    "\n\nKayıtlı notlar (kullanıcı tercihleri):\n"
                    + "\n".join(f"- {n.get('text', '')[:160]}" for n in notes)
                )
        return "".join(parts)

    def _drain_inbox(self, history: list) -> None:
        while True:
            try:
                msg = self.inbox.get_nowait()
            except queue.Empty:
                break
            history.append({"role": "user", "content": msg})
            self.emit("message", {"text": msg, "final": False, "incoming": True})

    def _compact_history(self, history: list) -> None:
        """Uzun görevlerde bağlamı taşırır: eski adımları tek özete indirger."""
        limit = max(6, int(self.manager.cfg.get("history_limit", 34)))
        if len(history) <= limit:
            return
        head = history[:2]
        split = max(2, len(history) - (limit - 3))
        # OpenAI protokolü: 'tool' mesajı önceki 'assistant.tool_calls' olmadan kalamaz.
        if history[split].get("role") == "tool":
            back = split
            while back > 2 and history[back].get("role") == "tool":
                back -= 1
            if history[back].get("role") == "assistant" and history[back].get("tool_calls"):
                split = back
        tail = history[split:]
        middle = history[2:split]
        steps: list[str] = []
        for item in middle:
            if item.get("role") == "tool":
                name = item.get("name") or "araç"
                body = str(item.get("content") or "").replace("\n", " ")
                steps.append(f"{name}: {body[:90]}")
            elif item.get("role") == "assistant":
                body = str(item.get("content") or "").strip().replace("\n", " ")
                if body:
                    steps.append(f"dedi: {body[:90]}")
        summary = "Önceki adımlar (özet):\n" + "\n".join(steps[-18:]) if steps else "Önceki adımlar: (yok)"
        compacted = head + [{"role": "user", "content": summary}] + tail
        history[:] = compacted
        self.emit("compacted", {"messages": len(middle)})

    def _trim_images(self, history: list) -> None:
        seen = 0
        for i in range(len(history) - 1, -1, -1):
            content = history[i].get("content")
            if isinstance(content, list) and any(
                isinstance(p, dict) and p.get("type") == "image_url" for p in content
            ):
                seen += 1
                if seen > 1:
                    history[i] = {"role": "user", "content": "[önceki ekran görüntüsü kaldırıldı]"}

    def _run(self) -> None:
        max_steps = int(self.manager.cfg.get("max_steps", 40))
        final_text = ""
        try:
            try:
                scr = pc.screen_info()["screen"]
                screen_txt = f"{scr['width']}x{scr['height']}"
            except Exception:
                screen_txt = "bilinmiyor"
            extra_context = self._conversation_context() if self.orchestrator else ""
            history = [
                {"role": "system", "content": self.system_prompt},
                {
                    "role": "user",
                    "content": (
                        f"Görev: {self.task}\n\n"
                        f"Bağlam: {datetime.now().strftime('%Y-%m-%d %H:%M')} · Windows · ekran {screen_txt}"
                        + extra_context
                    ),
                },
            ]
            self._drain_inbox(history)
            for step in range(max_steps):
                if self.stop_flag.is_set() or self.manager.halted:
                    self.status = "stopped"
                    break
                self._drain_inbox(history)
                self.status = "thinking"
                self.emit("status")

                msg = self.manager.llm.chat(history, tools=self.schemas, model=self.model)
                used_model = str(msg.get("_model") or self.model or "")
                if used_model and used_model != self.model:
                    self.last_model_used = used_model
                self.manager.record_usage(msg.get("_usage") or {}, used_model or self.model)
                text = msg.get("content") or ""
                if isinstance(text, list):
                    text = "\n".join(str(p.get("text", "")) for p in text if isinstance(p, dict))
                text = str(text).strip()
                calls = msg.get("tool_calls") or []

                assistant: dict = {"role": "assistant", "content": text}
                if calls:
                    assistant["tool_calls"] = calls
                history.append(assistant)

                if text:
                    self.last_message = text
                    final_text = text
                    self.emit("message", {"text": text, "final": not calls})

                if not calls and not text and step + 1 < max_steps:
                    # Boş yanıt: bir kez nazikçe dürt ve tekrar dene.
                    history.append(
                        {
                            "role": "user",
                            "content": "Yanıt boş geldi. Görevi sürdür ya da kısa bir sonuç yaz.",
                        }
                    )
                    continue

                if not calls:
                    self.status = "stopped" if self.stop_flag.is_set() else "done"
                    break

                self.status = "acting"
                self.emit("status")
                for call in calls:
                    if self.stop_flag.is_set() or self.manager.halted:
                        raise pc.Interrupted("Durduruldu")
                    fn = call.get("function", {}) if isinstance(call, dict) else {}
                    name = fn.get("name", "")
                    raw_args = fn.get("arguments") or "{}"
                    try:
                        args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
                    except Exception:
                        args = {"_raw": str(raw_args)}
                    self.last_action = f"{name} {_short_args(args, 90)}"
                    self.emit("tool", {"name": name, "args": _short_args(args)})
                    result = execute(name, args, self.ctx)
                    if self.manager.store is not None:
                        try:
                            self.manager.store.bump("tool_calls")
                        except Exception:
                            pass
                    image = None
                    if isinstance(result, dict) and "__image__" in result:
                        image = result.pop("__image__")
                    try:
                        out = json.dumps(result, ensure_ascii=False, default=str)
                    except Exception:
                        out = str(result)
                    history.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.get("id", ""),
                            "name": name,
                            "content": out[:8000],
                        }
                    )
                    if image:
                        history.append(
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": "İşte güncel ekran görüntüsü (koordinatlar bu görüntüye göre):"},
                                    {"type": "image_url", "image_url": {"url": self.manager.llm_image(image)}},
                                ],
                            }
                        )
                    self.emit("tool_done", {"name": name, "result": out[:240]})
                self._compact_history(history)
                self._trim_images(history)
            else:
                self.status = "stopped" if self.stop_flag.is_set() else "done"
                self.emit("message", {"text": "Adım sınırına ulaştım; görevi burada bırakıyorum.", "final": True})
        except pc.Interrupted:
            self.status = "stopped"
        except LLMError as exc:
            self.status = "error"
            self.emit("error", {"text": str(exc)})
        except Exception as exc:
            self.status = "error"
            self.emit("error", {"text": f"{type(exc).__name__}: {exc}"})
        finally:
            self._running = False
            self.last_action = "" if self.status in ("idle",) else self.last_action
            self.emit("status")
            self.manager._notify_parent(self, final_text)


class AgentManager:
    def __init__(self, cfg: dict, llm: LLMClient):
        self.cfg = cfg
        self.llm = llm
        self.agents: dict[str, Agent] = {}
        self.on_event = None
        self.speaker = None
        self.store = None
        self.ui = None
        self._lock = threading.RLock()
        self._counter = 0

    # ------------------------------------------------------------ events
    def emit(self, kind: str, agent: Agent | None, data: dict | None = None) -> None:
        if not self.on_event:
            return
        meta = {"id": agent.id, "name": agent.name, "role": agent.role} if agent else {"id": "-", "name": "-", "role": "-"}
        try:
            self.on_event(kind, meta, data or {})
        except Exception:
            pass

    def record_usage(self, usage: dict, model: str = "") -> None:
        """Token kullanımını ve istek sayısını istatistiklere yazar."""
        store = self.store
        if store is None or not isinstance(usage, dict):
            return
        try:
            prompt = int(usage.get("prompt_tokens") or 0)
            completion = int(usage.get("completion_tokens") or 0)
        except (TypeError, ValueError):
            return
        store.bump("requests")
        if prompt:
            store.bump("tokens_in", prompt)
        if completion:
            store.bump("tokens_out", completion)
        if model:
            lock = getattr(store, "_lock", None)
            if lock is not None:
                with lock:
                    by_model = store.data["stats"].setdefault("models_used", {})
                    by_model[model] = int(by_model.get(model, 0)) + 1
                    store.data["stats"]["models_used"] = dict(list(by_model.items())[-20:])
            else:
                by_model = store.data["stats"].setdefault("models_used", {})
                by_model[model] = int(by_model.get(model, 0)) + 1
                store.data["stats"]["models_used"] = dict(list(by_model.items())[-20:])
        store.flush()

    def llm_image(self, path: str) -> str:
        from llm import image_data_url

        return image_data_url(path)

    # ------------------------------------------------------------ lifecycle
    @property
    def halted(self) -> bool:
        return pc.Guard.stop.is_set()

    def create_agent(
        self,
        name: str,
        role: str,
        model: str | None = None,
        orchestrator: bool = False,
        team: str = "",
    ) -> Agent:
        with self._lock:
            if orchestrator:
                agent_id = "K"
            else:
                self._counter += 1
                agent_id = f"A{self._counter}"
            agent = Agent(
                manager=self,
                agent_id=agent_id,
                name=name,
                role=role,
                model=model or self.cfg.get("model", "auto"),
                orchestrator=orchestrator,
                team=team,
            )
            self.agents[agent_id] = agent
        self.emit("spawn", agent)
        return agent

    def spawn(
        self,
        name: str,
        role: str,
        task: str,
        model: str | None = None,
        parent: Agent | None = None,
        team: str = "",
    ) -> Agent:
        max_agents = int(self.cfg.get("max_agents", 6))
        with self._lock:
            workers = [a for a in self.agents.values() if not a.orchestrator]
            if len(workers) >= max_agents:
                raise RuntimeError(f"Ajan sınırı dolu ({max_agents}). Önce bir ajanı durdur.")
            agent = self.create_agent(name or "Ajan", role or "genel", model, orchestrator=False, team=team)
            agent.parent = parent
        agent.submit(task)
        return agent

    def get(self, agent_id: str) -> Agent | None:
        return self.agents.get(str(agent_id).strip().upper()) or self.agents.get(str(agent_id).strip())

    def team(self, name: str) -> list[Agent]:
        key = str(name or "").strip().lower()
        if not key:
            return []
        return [a for a in self.agents.values() if a.team and a.team.lower() == key]

    def teams(self) -> list[dict]:
        seen: dict[str, list[Agent]] = {}
        for a in self.agents.values():
            if a.team:
                seen.setdefault(a.team, []).append(a)
        out = []
        for name, members in seen.items():
            running = sum(1 for a in members if a.running)
            out.append(
                {
                    "team": name,
                    "size": len(members),
                    "running": running,
                    "agents": [a.describe() for a in members],
                }
            )
        return out

    @staticmethod
    def _team_ref(ref: str) -> str | None:
        text = str(ref or "").strip()
        lowered = text.lower()
        for prefix in ("team:", "takim:", "takım:", "t:", "@"):
            if lowered.startswith(prefix):
                return text[len(prefix):].strip()
        return None

    def tell(self, agent_id: str, message: str) -> dict:
        team_name = self._team_ref(agent_id)
        if team_name:
            members = self.team(team_name)
            if not members:
                return {"ok": False, "error": f"Takım bulunamadı: {team_name}"}
            started = 0
            for member in members:
                if member.running:
                    member.inbox.put(message)
                elif member.submit(message).get("started"):
                    started += 1
            return {
                "ok": True,
                "team": team_name,
                "members": [m.id for m in members],
                "started": started,
            }

        agent = self.get(agent_id)
        if not agent:
            return {"ok": False, "error": f"Ajan bulunamadı: {agent_id}"}
        if agent.running:
            agent.inbox.put(message)
            return {"ok": True, "agent": agent.id, "queued": True}
        return {"ok": True, "agent": agent.id, "started": agent.submit(message).get("started", False)}

    def spawn_team(
        self,
        team: str,
        mission: str,
        count: int = 3,
        roles: list[str] | None = None,
        model: str | None = None,
        parent: Agent | None = None,
    ) -> dict:
        name = str(team or "").strip() or f"Takım {len(self.teams()) + 1}"
        count = max(1, min(8, int(count)))
        roles = [r.strip() for r in (roles or []) if str(r).strip()]
        if not roles:
            roles = ["araştırmacı", "uygulayıcı", "denetçi", "gözlemci", "raporlayıcı", "destek"]
        created = []
        for i in range(count):
            role = roles[i % len(roles)]
            agent = self.spawn(
                name=f"{name} · {i + 1}",
                role=role,
                task=f"[Takım: {name}] {mission}",
                model=model,
                parent=parent,
                team=name,
            )
            created.append(agent.describe())
        return {"ok": True, "team": name, "agents": created}

    def stop_agent(self, agent_id: str) -> dict:
        team_name = self._team_ref(agent_id)
        if team_name:
            members = self.team(team_name)
            if not members:
                return {"ok": False, "error": f"Takım bulunamadı: {team_name}"}
            for member in members:
                member.stop()
            return {"ok": True, "team": team_name, "stopped": [m.id for m in members]}

        agent = self.get(agent_id)
        if not agent:
            return {"ok": False, "error": f"Ajan bulunamadı: {agent_id}"}
        agent.stop()
        return {"ok": True, "agent": agent.id}

    def halt_all(self) -> None:
        pc.Guard.stop.set()
        for agent in self.agents.values():
            agent.stop()
        self.emit("halt", None)

    def resume(self) -> None:
        pc.Guard.stop.clear()

    def describe_all(self) -> list[dict]:
        return [a.describe() for a in self.agents.values()]

    def _select_targets(self, ids: list[str]) -> list[Agent]:
        picked: list[Agent] = []
        for raw in ids:
            ref = str(raw or "").strip()
            if not ref:
                continue
            team_name = self._team_ref(ref)
            if team_name:
                picked.extend(self.team(team_name))
            else:
                agent = self.get(ref)
                if agent:
                    picked.append(agent)
        unique = {a.id: a for a in picked}
        return list(unique.values())

    def wait_agents(self, ids: list[str], timeout: float = 120) -> dict:
        selected = self._select_targets(ids) if ids else [a for a in self.agents.values() if not a.orchestrator]
        if ids and not selected:
            # Yanlış kimlik/takım adı verilirse "bitti" demek yerine hatayı söyle.
            return {
                "ok": False,
                "error": f"Eşleşen ajan/takım yok: {', '.join(str(i) for i in ids)}",
                "agents": [],
                "all_done": False,
            }
        deadline = time.time() + max(1.0, min(600.0, float(timeout)))
        while time.time() < deadline:
            if all(not a.running for a in selected):
                break
            if pc.Guard.stop.is_set():
                break
            time.sleep(0.4)
        return {
            "ok": True,
            "agents": [a.describe() for a in selected],
            "all_done": all(not a.running for a in selected),
        }

    def _notify_parent(self, agent: Agent, final_text: str) -> None:
        parent = agent.parent
        if agent.orchestrator or parent is None or parent is agent:
            return
        summary = (final_text or agent.last_message or "").strip() or "(rapor yok)"
        note = f"[{agent.id} · {agent.name} → {agent.status}] {summary[:1200]}"
        parent.inbox.put(note)
        self.emit("child_done", agent, {"text": note})
