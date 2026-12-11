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

## Sem cadastrar nada
- "abrir X": abre qualquer programa do menu Iniciar (Discord, Steam, Calculadora, jogos) ou site conhecido (100+ marcas).
- "pesquisa X no YouTube" / "procura X no Mercado Livre" / "pesquisa X" (usa o último site aberto, ou o Google).
- "fecha o X": fecha um programa aberto (como clicar no X da janela).
- Perguntas do PC: o que mais usa memória/processador, espaço nos discos, versão do Windows, placa de vídeo,
  internet e IP, tempo ligado, programas abertos e instalados.

## Otimizar e limpar
- "otimizar o computador para jogar CS2": aplica o perfil do jogo (tela Otimizar): fecha os programas escolhidos,
  energia em alto desempenho, Modo de Jogo, libera memória, desliga o cérebro de IA, abre o jogo e dá prioridade alta.
  "terminei de jogar" volta a energia e a IA como estavam. Sem nome de jogo: otimização geral.
- "limpa a memória", "o que tem de lixo no PC?" / "verificar disco", "limpa os temporários" (arquivos com mais de
  1 dia, relatórios de erro, cache de navegadores fechados), "limpa a lixeira".
- "fecha a janela da lixeira" / "fecha a pasta downloads": fecha janelas pelo título.

## Precisão (Whisper)
O nome do assistente é ouvido pelo Vosk (leve, sempre ligado). O pedido é transcrito pelo Whisper (offline),
que entende nomes em inglês. Baixe em Configurações > Precisão dos pedidos (small ~460 MB, ou base ~140 MB).
Medição com 206 áudios de teste "abrir <marca>": Vosk 41%, Whisper base 65% (0,75 s), Whisper small 82% (2,3 s).

## Cérebro de IA (grátis, offline)
Quando nenhum comando serve, a pergunta vai para uma IA local (Qwen 2.5 3B ou 1.5B, via llama.cpp) que recebe
um retrato do PC na hora (uso, processos, discos, temperaturas, programas abertos) e responde ou executa
uma ação (abrir, pesquisar, fechar, anotar, volume/bloquear). Usa a placa de vídeo se houver; senão, o processador.
Por segurança, uma ação só roda se o pedido tiver uma palavra que combine com ela (ex.: "fecha").
Liga/desliga na hora pelo botão da tela Início, pelo menu da bandeja ou dizendo "desliga o cérebro" /
"liga o cérebro": desligado, o motor fecha e libera ~2 GB de memória. Baixe em Configurações > Cérebro de IA. Para compilar, coloque o llama.cpp oficial (win-vulkan-x64) em engine/.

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
