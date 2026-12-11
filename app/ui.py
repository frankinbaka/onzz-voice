"""Telas do ONZZ Voice."""
import copy
import ctypes
import datetime
import os
import threading
import urllib.request
import uuid
import zipfile

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow,
                               QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QScrollArea, QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget)

from . import actions, asr, brain, brands, config, launcher, matcher, optimize
from .listener import Listener
from .tts import Speaker
from .widgets import QSS, Background, GradientLabel, Orb


def btn(text, kind="primary", slot=None):
    b = QPushButton(text)
    b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    if slot:
        b.clicked.connect(slot)
    return b


def label(text, kind=None, wrap=False):
    l = QLabel(text)
    if kind:
        l.setObjectName(kind)
    l.setWordWrap(wrap)
    return l


def card():
    f = QFrame()
    f.setObjectName("card")
    return f


def dark_titlebar(widget):
    try:
        v = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(int(widget.winId()), 20, ctypes.byref(v), 4)
    except Exception:
        pass


class Bridge(QObject):
    status = Signal(str)
    partial = Signal(str)
    heard = Signal(str)
    command = Signal(str)
    level = Signal(float)
    log = Signal(str, str)
    wake_captured = Signal(str)
    asr_done = Signal()
    brain_done = Signal()
    brain_progress = Signal(int)


# ---------------------------------------------------------------- download do modelo
class ModelDownloader(QThread):
    progress = Signal(int)
    finished_ok = Signal(str)
    failed = Signal(str)

    def run(self):
        os.makedirs(config.MODELS_DIR, exist_ok=True)
        zpath = os.path.join(config.MODELS_DIR, config.MODEL_NAME + ".zip")
        try:
            with urllib.request.urlopen(config.MODEL_URL, timeout=30) as r, open(zpath, "wb") as f:
                total = int(r.headers.get("Content-Length", 0)) or 1
                done = 0
                while chunk := r.read(256 * 1024):
                    f.write(chunk)
                    done += len(chunk)
                    self.progress.emit(int(done * 100 / total))
            with zipfile.ZipFile(zpath) as z:
                z.extractall(config.MODELS_DIR)
            os.remove(zpath)
            self.finished_ok.emit(os.path.join(config.MODELS_DIR, config.MODEL_NAME))
        except Exception as e:
            self.failed.emit(str(e))


# ---------------------------------------------------------------- editor de comando
class CommandEditor(QDialog):
    captured = Signal(str)

    def __init__(self, cmd, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.captured.connect(self._on_captured)
        self.setWindowTitle("Comando")
        self.setMinimumWidth(620)
        self.cmd = copy.deepcopy(cmd) if cmd else {"id": uuid.uuid4().hex[:8], "name": "", "phrases": [],
                                                   "actions": [{"type": "url", "value": ""}],
                                                   "reply": "", "enabled": True}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(10)
        lay.addWidget(GradientLabel("Comando", 26))
        lay.addWidget(label("NOME", "label"))
        self.name = QLineEdit(self.cmd["name"])
        self.name.setPlaceholderText("Ex.: Netflix no Chrome")
        lay.addWidget(self.name)
        ph_row = QHBoxLayout()
        ph_row.addWidget(label("FRASES QUE ATIVAM (UMA POR LINHA)", "label"))
        ph_row.addStretch()
        self.rec_btn = btn("🎤 Gravar frase", "ghost", self._record)
        self.rec_btn.setToolTip("Fale o comando: o app guarda do jeito que o reconhecimento entende. "
                                "Use para nomes como Netflix, Chrome e Afterburner.")
        ph_row.addWidget(self.rec_btn)
        lay.addLayout(ph_row)
        self.phrases = QPlainTextEdit("\n".join(self.cmd["phrases"]))
        self.phrases.setPlaceholderText("abrir netflix\nabre a netflix\nnetflix")
        self.phrases.setFixedHeight(100)
        lay.addWidget(self.phrases)
        lay.addWidget(label("RESPOSTA FALADA (OPCIONAL)", "label"))
        self.reply = QLineEdit(self.cmd.get("reply", ""))
        self.reply.setPlaceholderText("Ex.: Abrindo a Netflix")
        lay.addWidget(self.reply)
        lay.addWidget(label("O QUE ELE FAZ (EM ORDEM)", "label"))
        self.rows_box = QVBoxLayout()
        lay.addLayout(self.rows_box)
        self.rows = []
        for a in self.cmd["actions"]:
            self._add_row(a)
        lay.addWidget(btn("+ Adicionar ação", "ghost", lambda: self._add_row({"type": "url", "value": ""})),
                      0, Qt.AlignLeft)
        lay.addStretch()
        bottom = QHBoxLayout()
        bottom.addWidget(btn("Testar agora", "ghost", self._test))
        bottom.addStretch()
        bottom.addWidget(btn("Cancelar", "ghost", self.reject))
        bottom.addWidget(btn("Salvar", "primary", self._save))
        lay.addLayout(bottom)

    def showEvent(self, e):
        dark_titlebar(self)
        super().showEvent(e)

    def _record(self):
        lst = self.parent().listener
        if not (lst._thread and lst._thread.is_alive()):
            QMessageBox.information(self, "Microfone", "O reconhecimento de voz ainda não está ativo. "
                                    "Baixe o modelo de voz na tela Início.")
            return
        self.rec_btn.setText("Fale agora…")
        self.rec_btn.setEnabled(False)
        lst.capture(self.captured.emit)

    def _on_captured(self, text):
        self.rec_btn.setText("🎤 Gravar frase")
        self.rec_btn.setEnabled(True)
        cur = self.phrases.toPlainText().rstrip()
        self.phrases.setPlainText((cur + "\n" if cur else "") + text)

    def reject(self):
        self.parent().listener.cancel_capture()
        super().reject()

    def _add_row(self, a):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        kind = QComboBox()
        for k, v in actions.ACTION_TYPES.items():
            kind.addItem(v, k)
        kind.setCurrentIndex(max(0, kind.findData(a.get("type"))))
        value = QLineEdit(a.get("value", ""))
        system = QComboBox()
        for k, v in actions.SYSTEM_ACTIONS.items():
            system.addItem(v, k)
        if a.get("type") == "system":
            system.setCurrentIndex(max(0, system.findData(a.get("value"))))
        notec = QComboBox()
        for k, v in actions.NOTE_TARGETS.items():
            notec.addItem(v, k)
        if a.get("type") == "note":
            notec.setCurrentIndex(max(0, notec.findData(a.get("value"))))
        browse = btn("...", "ghost")
        browse.setFixedWidth(44)
        remove = btn("✕", "danger")
        remove.setFixedWidth(44)
        h.addWidget(kind, 2)
        h.addWidget(value, 5)
        h.addWidget(system, 5)
        h.addWidget(notec, 5)
        h.addWidget(browse)
        h.addWidget(remove)
        row = {"w": w, "kind": kind, "value": value, "system": system, "note": notec}

        def refresh():
            t = kind.currentData()
            value.setVisible(t not in ("system", "note"))
            system.setVisible(t == "system")
            notec.setVisible(t == "note")
            browse.setVisible(t in ("program", "folder"))
            value.setPlaceholderText({"url": "https://www.netflix.com", "program": "Caminho do .exe",
                                      "folder": "Caminho da pasta"}.get(t, ""))

        def pick():
            if kind.currentData() == "program":
                p, _ = QFileDialog.getOpenFileName(self, "Escolha o programa", "C:/Program Files",
                                                   "Programas (*.exe *.lnk *.bat);;Todos (*.*)")
            else:
                p = QFileDialog.getExistingDirectory(self, "Escolha a pasta")
            if p:
                value.setText(os.path.normpath(p))

        def drop():
            self.rows.remove(row)
            w.deleteLater()

        kind.currentIndexChanged.connect(refresh)
        browse.clicked.connect(pick)
        remove.clicked.connect(drop)
        refresh()
        self.rows.append(row)
        self.rows_box.addWidget(w)

    def _collect(self):
        acts = []
        for r in self.rows:
            t = r["kind"].currentData()
            v = {"system": r["system"].currentData(), "note": r["note"].currentData()}.get(t) \
                or r["value"].text().strip()
            if v:
                acts.append({"type": t, "value": v})
        self.cmd.update(name=self.name.text().strip(), reply=self.reply.text().strip(), actions=acts,
                        phrases=[p.strip() for p in self.phrases.toPlainText().splitlines() if p.strip()])
        return self.cmd

    def _test(self):
        cmd = self._collect()
        threading.Thread(target=lambda: self.parent().speaker.say(actions.run_command(cmd, self.cfg, "anota teste do ONZZ Voice")),
                         daemon=True).start()

    def _save(self):
        cmd = self._collect()
        if not cmd["name"] or not cmd["phrases"] or not cmd["actions"]:
            QMessageBox.warning(self, "Faltou algo", "Preencha o nome, pelo menos uma frase e uma ação.")
            return
        self.accept()


# ---------------------------------------------------------------- janela principal
class ProfileEditor(QDialog):
    """Perfil de otimização de um jogo."""

    def __init__(self, prof, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Perfil de jogo")
        self.setMinimumWidth(560)
        self.prof = copy.deepcopy(prof) if prof else optimize.profile("", [])
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 20)
        lay.setSpacing(8)

        def field(title, value, hint=""):
            lay.addWidget(label(title, "muted"))
            e = QLineEdit(value)
            e.setPlaceholderText(hint)
            lay.addWidget(e)
            return e
        self.name = field("Nome do jogo", self.prof["name"], "Ex.: CS2")
        self.aliases = field("Outros jeitos de falar (separe por vírgula)", ", ".join(self.prof.get("aliases", [])),
                             "Ex.: counter strike, cs")
        lay.addWidget(label("Abrir o jogo (deixe vazio para não abrir): nome do programa, link steam:// ou caminho",
                            "muted", True))
        row = QHBoxLayout()
        self.launch = QLineEdit(self.prof.get("launch", ""))
        self.launch.setPlaceholderText("Ex.: steam://rungameid/730")
        row.addWidget(self.launch, 1)
        row.addWidget(btn("...", "ghost", self._browse))
        lay.addLayout(row)
        self.process = field("Processo do jogo (para dar prioridade alta quando ele abrir)",
                             self.prof.get("process", ""), "Ex.: cs2.exe")
        self.close_apps = field("Programas para fechar antes de jogar (separe por vírgula)",
                                ", ".join(self.prof.get("close", [])), "Ex.: chrome, opera, epic games")
        self.checks = {}
        for key, text in [("free_ram", "Liberar memória RAM"),
                          ("power", "Energia em alto desempenho"),
                          ("game_mode", "Ativar o Modo de Jogo do Windows"),
                          ("priority", "Prioridade alta para o jogo"),
                          ("brain_off", "Desligar o cérebro de IA enquanto joga (libera ~2 GB)")]:
            c = QCheckBox(text)
            c.setChecked(self.prof.get(key, True))
            self.checks[key] = c
            lay.addWidget(c)
        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(btn("Cancelar", "ghost", self.reject))
        bottom.addWidget(btn("Salvar", "primary", self._save))
        lay.addLayout(bottom)

    def _browse(self):
        f, _ = QFileDialog.getOpenFileName(self, "Escolha o jogo", "", "Programas (*.exe *.lnk *.url)")
        if f:
            self.launch.setText(f)
            if f.lower().endswith(".exe") and not self.process.text():
                self.process.setText(os.path.basename(f))

    def _save(self):
        if not self.name.text().strip():
            QMessageBox.warning(self, "Perfil", "Dê um nome ao perfil.")
            return
        split = lambda e: [x.strip() for x in e.text().split(",") if x.strip()]
        self.prof.update(name=self.name.text().strip(), aliases=split(self.aliases),
                         launch=self.launch.text().strip(), process=self.process.text().strip(),
                         close=split(self.close_apps), **{k: c.isChecked() for k, c in self.checks.items()})
        self.accept()


class MainWindow(QMainWindow):
    STATUS_TEXT = {
        "listening": ("Ouvindo", "Diga “{w}” e o comando"),
        "awaiting": ("Pode falar", "Estou ouvindo o seu pedido…"),
        "thinking": ("Entendendo", "Transcrevendo o seu pedido…"),
        "paused": ("Pausado", "Clique em Ativar para voltar a ouvir"),
        "loading": ("Carregando", "Preparando o reconhecimento de voz…"),
        "nomodel": ("Falta o modelo de voz", "Baixe o pacote de voz em português (cerca de 31 MB, uma vez só)"),
    }

    def __init__(self, start_hidden=False):
        super().__init__()
        self.cfg = config.load()
        self.speaker = Speaker()
        self.speaker.voice_name = self.cfg.get("voice", "")
        self.bridge = Bridge()
        b = self.bridge
        self.transcriber = asr.Transcriber()
        self.brain = brain.Brain()
        if "game_profiles" not in self.cfg:
            self.cfg["game_profiles"] = copy.deepcopy(optimize.DEFAULT_PROFILES)
        if self.cfg.get("brain") == "off":
            self.cfg.update(brain="3b", brain_enabled=False)
        self.listener = Listener(self.speaker, self.transcriber, status=b.status.emit, partial=b.partial.emit,
                                 heard=b.heard.emit, command=b.command.emit, level=b.level.emit)
        b.status.connect(self._on_status)
        b.partial.connect(lambda t: self.live.setText(t))
        b.heard.connect(self._on_heard)
        b.command.connect(self._on_command)
        b.log.connect(self._log)
        b.wake_captured.connect(self._on_wake_captured)
        b.asr_done.connect(self._asr_finished)
        b.brain_done.connect(self._brain_finished)
        b.brain_progress.connect(lambda p: self.brain_btn.setText(f"Baixando… {p}%"))

        self.icon = QIcon(config.resource_path("assets", "icon.ico"))
        self.setWindowIcon(self.icon)
        self.setWindowTitle(config.APP_NAME)
        self.resize(1080, 720)
        self.setMinimumSize(920, 620)
        self.setStyleSheet(QSS)

        root = Background()
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._sidebar())
        self.stack = QStackedWidget()
        self.stack.addWidget(self._home_page())
        self.stack.addWidget(self._commands_page())
        self.stack.addWidget(self._optimize_page())
        self.stack.addWidget(self._settings_page())
        h.addWidget(self.stack, 1)
        self._go(0)
        self._tray()

        self.downloader = None
        self._start_listener()
        if not start_hidden:
            self.show()

    # ---------- layout
    def _sidebar(self):
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(230)
        v = QVBoxLayout(side)
        v.setContentsMargins(18, 24, 18, 20)
        v.setSpacing(6)
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(self.icon.pixmap(40, 40))
        brand.addWidget(logo)
        name = QLabel(f"<span style='font-weight:800;font-size:18px'>ONZZ</span> "
                      f"<span style='font-weight:800;font-size:18px;color:#63E6CF'>Voice</span>")
        brand.addWidget(name)
        brand.addStretch()
        v.addLayout(brand)
        v.addSpacing(26)
        self.nav = []
        for i, t in enumerate(["Início", "Comandos", "Otimizar", "Configurações"]):
            b = btn(t, "nav", lambda _=False, i=i: self._go(i))
            b.setCheckable(True)
            self.nav.append(b)
            v.addWidget(b)
        v.addStretch()
        v.addWidget(label(f"ONZZ Labs · v{config.APP_VERSION}", "muted"))
        return side

    def _go(self, i):
        self.stack.setCurrentIndex(i)
        for j, b in enumerate(self.nav):
            b.setChecked(i == j)

    def _page(self, pill, title, accent):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(40, 32, 40, 28)
        v.setSpacing(14)
        p = label(pill, "pill")
        v.addWidget(p, 0, Qt.AlignLeft)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(label(title, "h1"))
        row.addWidget(GradientLabel(accent, 34))
        row.addStretch()
        v.addLayout(row)
        return page, v

    def _home_page(self):
        page, v = self._page("ASSISTENTE DE VOZ", "Você fala,", "ele faz.")
        grid = QHBoxLayout()
        grid.setSpacing(18)

        left = card()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(24, 24, 24, 24)
        self.orb = Orb()
        lv.addWidget(self.orb, 1)
        self.status_title = label("", "h2")
        self.status_title.setAlignment(Qt.AlignCenter)
        self.status_sub = label("", "muted", True)
        self.status_sub.setAlignment(Qt.AlignCenter)
        lv.addWidget(self.status_title)
        lv.addWidget(self.status_sub)
        self.progress = QProgressBar()
        self.progress.hide()
        lv.addWidget(self.progress)
        self.main_btn = btn("Pausar", "primary", self._main_button)
        lv.addWidget(self.main_btn)
        self.brain_toggle = btn("", "ghost", lambda: self._set_brain(not self.cfg.get("brain_enabled", True)))
        self.brain_toggle.setToolTip("A IA usa uns 2 GB de memória enquanto está ligada. Desligada, a memória "
                                     "é liberada e os comandos normais continuam funcionando.")
        lv.addWidget(self.brain_toggle)
        grid.addWidget(left, 5)

        right = QVBoxLayout()
        right.setSpacing(18)
        heard = card()
        hv = QVBoxLayout(heard)
        hv.setContentsMargins(22, 18, 22, 18)
        hv.addWidget(label("ENTENDI", "label"))
        self.live = label("—", "h2", True)
        self.live.setMinimumHeight(56)
        hv.addWidget(self.live)
        test = QHBoxLayout()
        self.test_input = QLineEdit()
        self.test_input.setPlaceholderText("Ou digite um comando para testar, ex.: abrir netflix")
        self.test_input.returnPressed.connect(self._typed_command)
        test.addWidget(self.test_input, 1)
        test.addWidget(btn("Enviar", "ghost", self._typed_command))
        hv.addLayout(test)
        right.addWidget(heard)

        hist = card()
        hl = QVBoxLayout(hist)
        hl.setContentsMargins(22, 18, 22, 18)
        hl.addWidget(label("ATIVIDADE", "label"))
        self.history = QListWidget()
        self.history.setWordWrap(True)
        self.history.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        hl.addWidget(self.history, 1)
        right.addWidget(hist, 1)
        grid.addLayout(right, 6)
        v.addLayout(grid, 1)
        return page

    def _commands_page(self):
        page, v = self._page("DO SEU JEITO", "Seus", "comandos.")
        top = QHBoxLayout()
        top.addWidget(label("Cada comando tem frases que o ativam e uma ou mais ações. "
                            "Você não precisa falar a frase exata: ele entende parecido.", "muted", True), 1)
        top.addWidget(btn("+ Novo comando", "primary", lambda: self._edit(None)))
        v.addLayout(top)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setStyleSheet("background: transparent;")
        self.cmd_list = QVBoxLayout(holder)
        self.cmd_list.setSpacing(10)
        self.cmd_list.setContentsMargins(0, 0, 6, 0)
        scroll.setWidget(holder)
        v.addWidget(scroll, 1)
        self._render_commands()
        return page

    def _render_commands(self):
        while self.cmd_list.count():
            it = self.cmd_list.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for cmd in self.cfg["commands"]:
            c = card()
            g = QGridLayout(c)
            g.setContentsMargins(20, 14, 16, 14)
            g.setHorizontalSpacing(12)
            title = label(cmd["name"], "h2")
            title.setStyleSheet("font-size:15px")
            g.addWidget(title, 0, 0)
            chips = QHBoxLayout()
            chips.setSpacing(6)
            for ph in cmd["phrases"][:3]:
                chips.addWidget(label(ph, "chip"))
            if len(cmd["phrases"]) > 3:
                chips.addWidget(label(f"+{len(cmd['phrases']) - 3}", "muted"))
            chips.addStretch()
            g.addLayout(chips, 1, 0)
            g.addWidget(label(" → ".join(actions.describe_action(a) for a in cmd["actions"]), "muted", True), 2, 0)
            on = QCheckBox("Ativo")
            on.setChecked(cmd.get("enabled", True))
            on.toggled.connect(lambda val, cmd=cmd: (cmd.update(enabled=val), self._save()))
            g.addWidget(on, 0, 1, Qt.AlignRight)
            row = QHBoxLayout()
            row.addWidget(btn("Editar", "ghost", lambda _=False, cmd=cmd: self._edit(cmd)))
            row.addWidget(btn("Excluir", "danger", lambda _=False, cmd=cmd: self._delete(cmd)))
            g.addLayout(row, 1, 1, 2, 1, Qt.AlignRight | Qt.AlignBottom)
            g.setColumnStretch(0, 1)
            self.cmd_list.addWidget(c)
        self.cmd_list.addStretch()

    def _optimize_page(self):
        page, v = self._page("OTIMIZAR", "Modo", "jogo.")
        v.addWidget(label("Diga, por exemplo: “otimizar o computador para jogar CS2”, “limpa a memória”, "
                          "“o que tem de lixo no PC?”, “limpa os temporários”, “limpa a lixeira” e, depois de "
                          "jogar, “terminei de jogar”.", "muted", True))
        quick = QHBoxLayout()
        quick.setSpacing(8)
        for text, kind in [("Liberar memória", "ram"), ("Ver lixo", "scan"), ("Limpar temporários", "clean"),
                           ("Esvaziar lixeira", "recycle"), ("Voltar ao normal", "normal")]:
            quick.addWidget(btn(text, "ghost", lambda _=False, k=kind: self._run_opt(k, None, ask=True)))
        quick.addStretch()
        v.addLayout(quick)
        top = QHBoxLayout()
        top.addWidget(label("PERFIS DE JOGOS", "label"), 1)
        top.addWidget(btn("+ Novo perfil", "primary", lambda: self._edit_profile(None)))
        v.addLayout(top)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setObjectName("profholder")
        holder.setStyleSheet("#profholder { background: transparent; }")
        self.prof_list = QVBoxLayout(holder)
        self.prof_list.setSpacing(10)
        self.prof_list.setContentsMargins(0, 0, 6, 0)
        scroll.setWidget(holder)
        v.addWidget(scroll, 1)
        self._render_profiles()
        return page

    def _render_profiles(self):
        while self.prof_list.count():
            it = self.prof_list.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for prof in self.cfg["game_profiles"]:
            c = card()
            g = QGridLayout(c)
            g.setContentsMargins(20, 14, 16, 14)
            title = label(prof["name"], "h2")
            title.setStyleSheet("font-size:15px")
            g.addWidget(title, 0, 0)
            what = [t for k, t in [("free_ram", "libera memória"), ("power", "alto desempenho"),
                                   ("game_mode", "Modo de Jogo"), ("priority", "prioridade alta"),
                                   ("brain_off", "desliga a IA")] if prof.get(k)]
            if prof.get("close"):
                what.insert(0, "fecha " + ", ".join(prof["close"]))
            if prof.get("launch"):
                what.append("abre o jogo")
            g.addWidget(label(" · ".join(what) or "nada marcado", "muted", True), 1, 0)
            row = QHBoxLayout()
            row.addWidget(btn("▶ Otimizar agora", "primary",
                              lambda _=False, p=prof: self._run_opt("profile", p)))
            row.addWidget(btn("Editar", "ghost", lambda _=False, p=prof: self._edit_profile(p)))
            row.addWidget(btn("Excluir", "danger", lambda _=False, p=prof: self._delete_profile(p)))
            g.addLayout(row, 0, 1, 2, 1, Qt.AlignRight | Qt.AlignVCenter)
            g.setColumnStretch(0, 1)
            self.prof_list.addWidget(c)
        self.prof_list.addStretch()

    def _edit_profile(self, prof):
        dlg = ProfileEditor(prof, self)
        dlg.setStyleSheet(QSS)
        if dlg.exec():
            new = dlg.prof
            idx = next((i for i, p in enumerate(self.cfg["game_profiles"]) if p["id"] == new["id"]), None)
            if idx is None:
                self.cfg["game_profiles"].append(new)
            else:
                self.cfg["game_profiles"][idx] = new
            config.save(self.cfg)
            self._render_profiles()

    def _delete_profile(self, prof):
        if QMessageBox.question(self, "Excluir", f"Excluir o perfil “{prof['name']}”?") == QMessageBox.Yes:
            self.cfg["game_profiles"] = [p for p in self.cfg["game_profiles"] if p["id"] != prof["id"]]
            config.save(self.cfg)
            self._render_profiles()

    def _run_opt(self, kind, prof, ask=False):
        """Otimização/limpeza. A parte de tela (cérebro de IA) roda aqui; o resto numa thread."""
        if kind == "recycle" and ask:
            n, size = optimize.recycle_info()
            if n <= 0:
                return self._log("💬", "A lixeira já está vazia.")
            if QMessageBox.question(self, "Esvaziar lixeira", f"Apagar para sempre {n} itens da lixeira "
                                    f"({size / 1024 ** 2:.0f} MB)? Isso não pode ser desfeito.") != QMessageBox.Yes:
                return
        restore = self.cfg.setdefault("opt_restore", {})
        if kind == "profile" and prof.get("brain_off") and self.cfg.get("brain_enabled", True):
            restore["brain"] = True
            self._set_brain(False, quiet=True)
        if kind == "normal" and restore.get("brain"):
            self._set_brain(True, quiet=True)
        busy = {"profile": f"Otimizando para o {prof['name']}…" if prof else "", "optimize": "Otimizando o PC…",
                "scan": "Procurando lixo no PC…", "clean": "Limpando…", "ram": "Liberando memória…"}.get(kind)
        if busy:
            self._log("⚙", busy)

        def work():
            try:
                msg = optimize.run(kind, prof, self.cfg)
            except Exception as e:
                msg = f"Deu erro: {e}"
            config.save(self.cfg)
            self.bridge.log.emit("💬", msg)
            if self.cfg.get("speak_replies"):
                self.speaker.say(msg)
        threading.Thread(target=work, daemon=True).start()

    def _settings_page(self):
        page, v = self._page("CONFIGURAÇÕES", "Ajuste", "do seu jeito.")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        holder = QWidget()
        holder.setStyleSheet("background: transparent;")
        col = QVBoxLayout(holder)
        col.setSpacing(14)
        col.setContentsMargins(0, 0, 6, 0)

        def section(title):
            c = card()
            lay = QVBoxLayout(c)
            lay.setContentsMargins(22, 18, 22, 18)
            lay.setSpacing(8)
            lay.addWidget(label(title, "label"))
            col.addWidget(c)
            return lay

        s = section("NOME DO ASSISTENTE (PALAVRA DE ATIVAÇÃO)")
        self.wake = QLineEdit(self.cfg["wake_word"])
        self.wake.setPlaceholderText("Ex.: pc, jarvis, computador")
        s.addWidget(self.wake)
        s.addWidget(label("Outras formas como ela pode ser ouvida (separe por vírgula). "
                          "Ajuda quando o reconhecimento escreve diferente, ex.: “pê cê”.", "muted", True))
        self.aliases = QLineEdit(", ".join(self.cfg.get("wake_aliases", [])))
        arow = QHBoxLayout()
        arow.addWidget(self.aliases, 1)
        self.wake_rec = btn("🎤 Gravar como eu falo", "ghost", self._record_wake)
        arow.addWidget(self.wake_rec)
        s.addLayout(arow)
        s.addWidget(label("O que ele responde quando você chama só pelo nome (deixe vazio para só um bipe)",
                          "muted", True))
        self.greeting = QLineEdit(self.cfg.get("greeting", ""))
        self.greeting.setPlaceholderText("Oi, como posso ajudar?")
        s.addWidget(self.greeting)

        s = section("MICROFONE E VOZ")
        s.addWidget(label("Microfone", "muted"))
        self.mic = QComboBox()
        self.mic.addItem("Padrão do Windows", None)
        try:
            import sounddevice as sd
            default_api = sd.default.hostapi if isinstance(sd.default.hostapi, int) else 0
            for i, d in enumerate(sd.query_devices()):
                if d["max_input_channels"] > 0 and d["hostapi"] == default_api:
                    self.mic.addItem(d["name"], i)
        except Exception:
            pass
        self.mic.setCurrentIndex(max(0, self.mic.findData(self.cfg.get("mic_device"))))
        s.addWidget(self.mic)
        s.addWidget(label("Voz das respostas", "muted"))
        self.voice = QComboBox()
        for data, name in config.VOICES:
            self.voice.addItem(name, data)
        self.voice.addItem("Windows · automática (funciona sem internet)", "")
        for name in Speaker.list_voices():
            self.voice.addItem(f"Windows · {name}", f"sapi:{name}")
        cur = self.cfg.get("voice", "")
        if cur and not cur.startswith(("edge:", "sapi:")):
            cur = f"sapi:{cur}"
        self.voice.setCurrentIndex(max(0, self.voice.findData(cur)))
        vrow = QHBoxLayout()
        vrow.addWidget(self.voice, 1)
        vrow.addWidget(btn("▶ Ouvir", "ghost", self._preview_voice))
        s.addLayout(vrow)
        s.addWidget(label("As vozes de IA precisam de internet. Sem internet, ele responde com a voz do Windows.",
                          "muted", True))
        self.speak = QCheckBox("Responder falando")
        self.speak.setChecked(self.cfg.get("speak_replies", True))
        s.addWidget(self.speak)
        self.precise = QCheckBox("Modo restrito: só palavras dos seus comandos")
        self.precise.setChecked(self.cfg.get("precise_mode", False))
        s.addWidget(self.precise)

        s = section("NAVEGADOR E SISTEMA")
        self.browser = QComboBox()
        self.browser.addItem("Google Chrome", "chrome")
        self.browser.addItem("Navegador padrão do Windows", "default")
        self.browser.setCurrentIndex(max(0, self.browser.findData(self.cfg.get("browser", "chrome"))))
        s.addWidget(self.browser)
        self.autostart = QCheckBox("Iniciar junto com o Windows (na bandeja)")
        self.autostart.setChecked(self.cfg.get("start_with_windows", False))
        s.addWidget(self.autostart)

        s = section("PRECISÃO DOS PEDIDOS (WHISPER)")
        s.addWidget(label("O nome do assistente é ouvido pelo modelo leve; o pedido é transcrito pelo Whisper, "
                          "que entende nomes em inglês (Netflix, Spotify, Discord...). Funciona sem internet.",
                          "muted", True))
        self.asr_box = QComboBox()
        for k, (lbl, _repo) in asr.SIZES.items():
            self.asr_box.addItem(lbl, k)
        self.asr_box.addItem("Básico (só o modelo leve, mais fraco com nomes em inglês)", "off")
        self.asr_box.setCurrentIndex(max(0, self.asr_box.findData(self.cfg.get("asr", "small"))))
        s.addWidget(self.asr_box)
        self.asr_label = label("", "muted", True)
        s.addWidget(self.asr_label)
        self.asr_btn = btn("Baixar modelo de precisão", "ghost", self._download_asr)
        s.addWidget(self.asr_btn, 0, Qt.AlignLeft)
        self.asr_box.currentIndexChanged.connect(self._refresh_asr_label)
        self._refresh_asr_label()

        s = section("CÉREBRO DE IA (GRÁTIS, FUNCIONA SEM INTERNET)")
        s.addWidget(label("Quando nenhum comando serve, a pergunta vai para uma IA que roda no próprio PC "
                          "(Qwen 2.5). Ela conhece o estado do PC na hora e pode responder ou executar ações. "
                          "Usa uns 2 a 3 GB de memória enquanto o app está aberto.", "muted", True))
        self.brain_box = QComboBox()
        for k, (lbl, _r, _f) in brain.MODELS.items():
            self.brain_box.addItem(lbl, k)
        self.brain_box.setCurrentIndex(max(0, self.brain_box.findData(self.cfg.get("brain", "3b"))))
        s.addWidget(self.brain_box)
        self.brain_label = label("", "muted", True)
        s.addWidget(self.brain_label)
        self.brain_btn = btn("Baixar cérebro de IA", "ghost", self._download_brain)
        s.addWidget(self.brain_btn, 0, Qt.AlignLeft)
        self.brain_box.currentIndexChanged.connect(self._refresh_brain_label)
        self._refresh_brain_label()

        s = section("MODELO DE VOZ")
        self.model_label = label("", "muted", True)
        s.addWidget(self.model_label)
        mrow = QHBoxLayout()
        mrow.addWidget(btn("Baixar modelo em português", "ghost", self._download_model))
        mrow.addWidget(btn("Usar outra pasta de modelo…", "ghost", self._pick_model))
        mrow.addStretch()
        s.addLayout(mrow)
        self._refresh_model_label()

        col.addStretch()
        for cb in holder.findChildren(QComboBox):  # textos longos não alargam a tela
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(12)
        scroll.setWidget(holder)
        v.addWidget(scroll, 1)
        save_row = QHBoxLayout()
        save_row.addStretch()
        save_row.addWidget(btn("Salvar configurações", "primary", self._save_settings))
        v.addLayout(save_row)
        return page

    def _preview_voice(self):
        self.speaker.voice_name = self.voice.currentData()
        self.speaker.say(f"Oi! Eu sou o seu assistente. É só dizer {self.wake.text().strip() or 'pc'} e o comando.")

    def _record_wake(self):
        if not (self.listener._thread and self.listener._thread.is_alive()):
            QMessageBox.information(self, "Microfone", "Baixe o modelo de voz na tela Início primeiro.")
            return
        self.wake_rec.setText("Diga só a palavra…")
        self.wake_rec.setEnabled(False)
        self.listener.capture(self.bridge.wake_captured.emit)

    def _on_wake_captured(self, text):
        self.wake_rec.setText("🎤 Gravar como eu falo")
        self.wake_rec.setEnabled(True)
        cur = [a.strip() for a in self.aliases.text().split(",") if a.strip()]
        if text not in cur:
            cur.append(text)
        self.aliases.setText(", ".join(cur))
        self.tray.showMessage(config.APP_NAME, f"Ouvi “{text}”. Clique em Salvar configurações.", self.icon, 3000)

    # ---------- bandeja
    def _tray(self):
        self.tray = QSystemTrayIcon(self.icon, self)
        self.tray.setToolTip(config.APP_NAME)
        m = QMenu()
        m.setStyleSheet(QSS + "QMenu{background:#0F1D3D;border:1px solid #1D3566;padding:6px}"
                              "QMenu::item{padding:6px 18px;border-radius:6px}"
                              "QMenu::item:selected{background:#173a6b}")
        m.addAction(QAction("Abrir", self, triggered=self._restore))
        self.tray_pause = QAction("Pausar", self, triggered=self._toggle_pause)
        m.addAction(self.tray_pause)
        self.tray_brain = QAction("Cérebro de IA ligado", self, checkable=True,
                                  triggered=lambda on: self._set_brain(on))
        m.addAction(self.tray_brain)
        m.addSeparator()
        m.addAction(QAction("Sair", self, triggered=self._quit))
        self.tray.setContextMenu(m)
        self.tray.activated.connect(lambda r: self._restore() if r == QSystemTrayIcon.Trigger else None)
        self.tray.show()
        self._tray_hint_shown = False
        self._refresh_brain_toggle()

    def _restore(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        e.ignore()
        self.hide()
        if not self._tray_hint_shown:
            self.tray.showMessage(config.APP_NAME, "Continuo ouvindo aqui na bandeja. "
                                  "Clique com o botão direito para sair.", self.icon, 4000)
            self._tray_hint_shown = True

    def _quit(self):
        self.listener.stop()
        self.brain.stop()
        self.tray.hide()
        from PySide6.QtWidgets import QApplication
        QApplication.quit()

    def showEvent(self, e):
        dark_titlebar(self)
        super().showEvent(e)

    # ---------- voz
    def _start_listener(self):
        path = config.model_dir(self.cfg)
        if not path:
            self._on_status("nomodel")
            return
        self.listener.start(self.cfg, path)
        if self.cfg.get("brain_enabled", True) and brain.is_installed(self.cfg.get("brain", "3b")):
            threading.Thread(target=lambda: self.brain.ready_for(self.cfg), daemon=True).start()
        size = self.cfg.get("asr", "small")
        if size != "off" and asr.is_installed(size):  # carrega já, para o 1º pedido não demorar
            threading.Thread(target=lambda: self.transcriber.ready_for(self.cfg), daemon=True).start()
        elif size != "off":
            self._log("ℹ", "Para entender nomes em inglês (Netflix, Spotify...), baixe o modelo de precisão "
                           "em Configurações")

    def _on_status(self, s):
        prev, self.state = getattr(self, "state", None), s
        if s in ("awaiting", "thinking") and self.cfg.get("brain_enabled", True):
            brain.prefetch()
        if s.startswith("error:"):
            self.orb.set_state("off")
            self.status_title.setText("Ops")
            self.status_sub.setText(s[6:])
            self.main_btn.setText("Tentar de novo")
            return
        if s == "awaiting" and prev != "awaiting":  # chamado só pelo nome: responde e espera o pedido
            greet = self.cfg.get("greeting", "").strip()
            if greet and self.cfg.get("speak_replies", True):
                self.speaker.say(greet)
                self._notify(greet)
            else:
                import winsound
                threading.Thread(target=lambda: winsound.Beep(880, 120), daemon=True).start()
        self.orb.set_state("off" if s == "nomodel" else s)
        t, sub = self.STATUS_TEXT.get(s, (s, ""))
        self.status_title.setText(t)
        self.status_sub.setText(sub.format(w=self.cfg["wake_word"].upper()))
        self.main_btn.setText({"nomodel": "Baixar modelo de voz", "paused": "Ativar"}.get(s, "Pausar"))
        self.main_btn.setEnabled(s != "loading")
        self.tray_pause.setText("Ativar" if s == "paused" else "Pausar")

    def _main_button(self):
        s = getattr(self, "state", "")
        if s == "nomodel":
            self._download_model()
        elif s.startswith("error:"):
            self._start_listener()
        else:
            self._toggle_pause()

    def _toggle_pause(self):
        self.listener.paused = not self.listener.paused
        self._on_status("paused" if self.listener.paused else "listening")

    def _on_heard(self, text):
        self.live.setText(text)
        if getattr(self, "state", "") != "listening":
            return
        found, _ = matcher.split_wake(text, [self.cfg["wake_word"], *self.cfg.get("wake_aliases", [])])
        if not found:
            self.status_sub.setText(f"Ouvi, mas sem o nome “{self.cfg['wake_word']}”. Diga o nome antes do "
                                    "comando, ou use 🎤 Gravar como eu falo em Configurações.")

    def _typed_command(self):
        t = self.test_input.text().strip()
        if t:
            self.test_input.clear()
            self.live.setText(t)
            self._on_command(t)

    def _on_command(self, text):
        words = set(matcher.normalize(text))
        if words & {"cerebro", "inteligencia"}:
            if words & {"desliga", "desligar", "desative", "desativa", "desativar", "pausa"}:
                return self._set_brain(False, speak=True)
            if words & {"liga", "ligar", "ative", "ativa", "ativar", "religa", "volta"}:
                return self._set_brain(True, speak=True)
        opt = optimize.route(text, self.cfg)
        if opt:
            self._log("▶", f"“{text}”")
            return self._run_opt(*opt)
        # nomes em inglês ditos em português ("néti fliques") viram o nome certo ("netflix")
        canon, found = brands.canonicalize(text)
        if found:
            self.live.setText(canon)
            text = canon  # sem marca na frase, o texto original fica (com acentos, para ditados)
        kind, _ = launcher.verb_of(text)
        if kind in ("search", "close"):  # pesquisar e fechar são sempre genéricos
            return self._generic(text)
        # num ditado ("anota comprar pão") só a parte até "anota" escolhe o comando
        words = text.split()
        cut = next((i for i, w in enumerate(words) if w.lower() in actions.DICTATION_WORDS), None)
        key = " ".join(words[:cut + 1]) if cut is not None else text
        cmd, _ = matcher.find_command(key, self.cfg["commands"])
        if not cmd and kind == "open":
            return self._generic(text)
        if not cmd:
            self._log("▶", f"“{text}”")
            threading.Thread(target=lambda: self._think(text), daemon=True).start()
            return
        self._log("▶", f"{cmd['name']}  ·  “{text}”")

        def work():
            msg = actions.run_command(cmd, self.cfg, text)
            if msg and msg != cmd.get("reply"):
                self.bridge.log.emit("💬", msg)
            if msg and self.cfg.get("speak_replies"):
                self.speaker.say(msg)
        threading.Thread(target=work, daemon=True).start()

    def _generic(self, text):
        def work():
            try:
                msg = launcher.handle(text, self.cfg)
            except Exception as e:
                msg = f"Erro: {e}"
            if not msg:
                return self._think(text)
            self.bridge.log.emit("💬", msg)
            if self.cfg.get("speak_replies"):
                self.speaker.say(msg)
        self._log("▶", f"“{text}”")
        threading.Thread(target=work, daemon=True).start()

    def _think(self, text):
        """Roda numa thread: pergunta ao cérebro de IA local; sem ele, diz que não entendeu."""
        try:
            ready = self.cfg.get("brain_enabled", True) and self.brain.ready_for(self.cfg)
        except Exception as e:
            ready = False
            self.bridge.log.emit("?", f"Cérebro de IA indisponível: {e}")
        if not ready:
            self.bridge.log.emit("?", f"Não entendi: “{text}”")
            if self.cfg.get("speak_replies"):
                self.speaker.say("Não entendi")
            return
        self.bridge.status.emit("thinking")
        try:
            plan = self.brain.think(text, self.cfg)
            msg = brain.execute(plan, self.cfg, text)
        except Exception as e:
            msg = f"Deu erro ao pensar: {e}"
        self.bridge.status.emit("paused" if self.listener.paused else "listening")
        self.bridge.log.emit("🧠", msg)
        if self.cfg.get("speak_replies"):
            self.speaker.say(msg)

    def _notify(self, text):
        if not self.isVisible():  # na bandeja: mostra a resposta escrita também
            self.tray.showMessage(config.APP_NAME, text, self.icon, 5000)

    def _log(self, icon, text):
        if icon in ("💬", "?", "🧠"):
            self._notify(text)
        self.history.insertItem(0, f"{datetime.datetime.now():%H:%M}   {icon}  {text}")
        while self.history.count() > 200:
            self.history.takeItem(self.history.count() - 1)

    # ---------- comandos
    def _edit(self, cmd):
        dlg = CommandEditor(cmd, self.cfg, self)
        dlg.setStyleSheet(QSS)
        if dlg.exec():
            new = dlg.cmd
            idx = next((i for i, c in enumerate(self.cfg["commands"]) if c["id"] == new["id"]), None)
            if idx is None:
                self.cfg["commands"].append(new)
            else:
                self.cfg["commands"][idx] = new
            self._save()
            self._render_commands()

    def _delete(self, cmd):
        if QMessageBox.question(self, "Excluir", f"Excluir o comando “{cmd['name']}”?") == QMessageBox.Yes:
            self.cfg["commands"] = [c for c in self.cfg["commands"] if c["id"] != cmd["id"]]
            self._save()
            self._render_commands()

    def _save(self):
        config.save(self.cfg)
        if config.model_dir(self.cfg):
            self.listener.start(self.cfg, config.model_dir(self.cfg))  # recarrega o vocabulário

    # ---------- configurações
    def _save_settings(self):
        wake = self.wake.text().strip() or "pc"
        self.cfg.update(
            wake_word=wake,
            wake_aliases=[a.strip() for a in self.aliases.text().split(",") if a.strip()],
            greeting=self.greeting.text().strip(), asr=self.asr_box.currentData(),
            brain=self.brain_box.currentData() or "3b",
            mic_device=self.mic.currentData(), voice=self.voice.currentData(),
            speak_replies=self.speak.isChecked(), precise_mode=self.precise.isChecked(),
            browser=self.browser.currentData(), start_with_windows=self.autostart.isChecked())
        self.speaker.voice_name = self.cfg["voice"]
        try:
            config.set_autostart(self.cfg["start_with_windows"])
        except OSError as e:
            QMessageBox.warning(self, "Aviso", f"Não consegui ajustar o início automático: {e}")
        self._save()
        self._set_brain(self.cfg.get("brain_enabled", True), quiet=True)  # aplica troca de tamanho na hora
        if getattr(self, "state", "") in ("listening", "paused", "awaiting"):
            self._on_status(self.state)
        self.tray.showMessage(config.APP_NAME, "Configurações salvas.", self.icon, 2000)

    def _set_brain(self, on, speak=False, quiet=False):
        """Liga/desliga o cérebro de IA na hora. Desligado, o motor fecha e a memória volta para o Windows."""
        size = self.cfg.get("brain", "3b")
        if on and not brain.is_installed(size):
            msg = "O cérebro de IA ainda não foi baixado. Baixe em Configurações."
            self._go(3)
            self._restore()
            on = False
        else:
            msg = ("Cérebro de IA ligado." if on else
                   "Cérebro de IA desligado. A memória foi liberada.")
        changed = self.cfg.get("brain_enabled", True) != on
        self.cfg["brain_enabled"] = on
        config.save(self.cfg)
        if on:
            threading.Thread(target=lambda: self.brain.ready_for(self.cfg), daemon=True).start()
        else:
            self.brain.stop()
        self._refresh_brain_toggle()
        if quiet and not changed:
            return
        self._log("🧠", msg) if (speak or not quiet) else None
        if speak and self.cfg.get("speak_replies"):
            self.speaker.say(msg)

    def _refresh_brain_toggle(self):
        on = self.cfg.get("brain_enabled", True)
        if hasattr(self, "brain_toggle"):
            self.brain_toggle.setText("🧠  Cérebro de IA: ligado  (usa ~2 GB)" if on else
                                      "🧠  Cérebro de IA: desligado  (memória livre)")
        if hasattr(self, "tray_brain"):
            self.tray_brain.setChecked(on)
        if hasattr(self, "brain_label"):
            self._refresh_brain_label()

    def _refresh_brain_label(self):
        size = self.brain_box.currentData()
        if not self.cfg.get("brain_enabled", True):
            self.brain_label.setText("Desligado agora (pela tela Início, pela bandeja ou dizendo “liga o cérebro”).")
            self.brain_btn.setVisible(not brain.is_installed(size))
        elif brain.is_installed(size):
            self.brain_label.setText("Instalado e pronto.")
            self.brain_btn.hide()
        else:
            self.brain_label.setText("Ainda não baixado.")
            self.brain_btn.show()

    def _download_brain(self):
        size = self.brain_box.currentData()
        self.brain_btn.setEnabled(False)

        def work():
            try:
                brain.download(size, lambda p: self.bridge.brain_progress.emit(p))
                self.bridge.log.emit("✔", "Cérebro de IA instalado")
            except Exception as e:
                self.bridge.log.emit("?", f"Falha ao baixar o cérebro de IA: {e}")
            self.bridge.brain_done.emit()
        threading.Thread(target=work, daemon=True).start()

    def _brain_finished(self):
        self.brain_btn.setEnabled(True)
        self.brain_btn.setText("Baixar cérebro de IA")
        self._refresh_brain_label()
        if brain.is_installed(self.brain_box.currentData()):
            self.cfg["brain"] = self.brain_box.currentData()
            self._set_brain(True)

    def _refresh_asr_label(self):
        size = self.asr_box.currentData()
        if size == "off":
            self.asr_label.setText("Usando só o modelo leve.")
            self.asr_btn.hide()
        elif asr.is_installed(size):
            self.asr_label.setText("Instalado e pronto.")
            self.asr_btn.hide()
        else:
            self.asr_label.setText("Ainda não baixado. Até baixar, ele usa o modelo leve.")
            self.asr_btn.show()

    def _download_asr(self):
        size = self.asr_box.currentData()
        self.asr_btn.setEnabled(False)
        self.asr_btn.setText("Baixando… (pode levar alguns minutos)")

        def work():
            try:
                asr.download(size)
                self.bridge.log.emit("✔", "Modelo de precisão instalado")
            except Exception as e:
                self.bridge.log.emit("?", f"Falha ao baixar o modelo de precisão: {e}")
            self.bridge.asr_done.emit()
        threading.Thread(target=work, daemon=True).start()

    def _asr_finished(self):
        self.asr_btn.setEnabled(True)
        self.asr_btn.setText("Baixar modelo de precisão")
        self._refresh_asr_label()
        if asr.is_installed(self.asr_box.currentData()):
            self.cfg["asr"] = self.asr_box.currentData()
            config.save(self.cfg)
            threading.Thread(target=lambda: self.transcriber.ready_for(self.cfg), daemon=True).start()

    def _refresh_model_label(self):
        p = config.model_dir(self.cfg)
        self.model_label.setText(f"Instalado em: {p}".replace("\\", "\\\u200b") if p else
                                 "Nenhum modelo instalado. O padrão é o Vosk português (31 MB), "
                                 "que funciona sem internet depois de baixado.")

    def _download_model(self):
        if self.downloader and self.downloader.isRunning():
            return
        self._go(0)
        self.progress.setValue(0)
        self.progress.show()
        self.main_btn.setEnabled(False)
        self.status_title.setText("Baixando modelo de voz")
        self.status_sub.setText("alphacephei.com · cerca de 31 MB")
        self.downloader = ModelDownloader()
        self.downloader.progress.connect(self.progress.setValue)
        self.downloader.finished_ok.connect(self._model_ready)
        self.downloader.failed.connect(self._model_failed)
        self.downloader.start()

    def _model_ready(self, path):
        self.progress.hide()
        self.main_btn.setEnabled(True)
        self.cfg["model_path"] = path
        config.save(self.cfg)
        self._refresh_model_label()
        self._start_listener()

    def _model_failed(self, err):
        self.progress.hide()
        self.main_btn.setEnabled(True)
        self._on_status("nomodel")
        QMessageBox.warning(self, "Download falhou", f"Não consegui baixar o modelo:\n{err}")

    def _pick_model(self):
        p = QFileDialog.getExistingDirectory(self, "Pasta do modelo Vosk")
        if p:
            self.cfg["model_path"] = os.path.normpath(p)
            if not config.model_dir(self.cfg):
                QMessageBox.warning(self, "Modelo inválido", "Essa pasta não parece ser um modelo Vosk.")
                return
            config.save(self.cfg)
            self._refresh_model_label()
            self._start_listener()
