# ONZZ Voice — assistente de voz para Windows (ONZZ Labs)

## Instalar
Rode `dist\ONZZVoice-Setup-1.0.0.exe`. Na primeira vez, clique em **Baixar modelo de voz** (31 MB, uma vez só;
depois o reconhecimento funciona sem internet).

## Usar
Diga o nome do assistente (padrão: **PC**) e o comando, na mesma frase ou depois do bipe:
- "PC, abre o Chrome no Facebook" / "PC, abre a Netflix"
- "PC, qual a temperatura?" · "PC, quanto está consumindo de memória RAM?" · "PC, uso do processador"
- "PC, abre o bloco de notas e anota comprar pão" · "PC, anota ligar pro João" (nota autoadesiva)
- "PC, abre o CapCut" · "PC, que horas são?" · "PC, aumenta o volume" · "PC, bloquear"

Fechar a janela deixa ele na bandeja (perto do relógio), sempre ouvindo. Com a janela fechada, as respostas
também aparecem como notificação.

## Dicas
- Palavras estrangeiras (Netflix, Chrome, Afterburner, CapCut) o modelo pode escrever diferente. No editor do
  comando, use **🎤 Gravar frase**: você fala e ele guarda do jeito que entendeu.
- Para o nome do assistente, use **🎤 Gravar como eu falo** em Configurações.
- Temperatura: deixe o MSI Afterburner aberto (ou o LibreHardwareMonitor). GPU NVIDIA funciona direto.
- Vozes de IA (Francisca, Antônio, Thalita) precisam de internet; sem ela, usa a voz do Windows.

## Desenvolver
Python 3.12 + `pip install PySide6-Essentials vosk sounddevice pywin32 numpy edge-tts pyinstaller pillow`.
Rodar: `python main.py`. Gerar instalador: `.\build.ps1 -Python caminho\python.exe` (precisa do Inno Setup 6).
Comandos e configurações ficam em `%APPDATA%\ONZZVoice\config.json`.

Estrutura: `app/listener.py` (microfone + Vosk), `app/matcher.py` (entende a frase), `app/actions.py` (o que ele faz),
`app/sensors.py` (temperatura, RAM, CPU), `app/tts.py` (voz), `app/ui.py` + `app/widgets.py` (telas).
