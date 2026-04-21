# BenderRemote - Changelog

## v1.0.1 (2026-04-21)
### Correções
- Corrigido erro VTE `DO_NOT_REAP_CHILD` incompatível com VTE 0.76 (Ubuntu 25.10)
- Terminal SSH agora abre corretamente

## v1.0.0 (2026-04-21)
### Funcionalidades iniciais
- Árvore de pastas e subpastas recolhida por padrão
- Terminal SSH embutido em abas (via VTE)
- Conexão RDP via xfreerdp3
- Banco de dados SQLite local (~/.benderremote/)
- Importador de sessões do MobaXterm (.mxtsessions)
- Busca em tempo real por nome/host
- Criar, editar e excluir sessões e pastas
- Menu de contexto (botão direito) na árvore
- Suporte a chave SSH privada

## v1.0.2 (2026-04-21)
### Melhorias
- Busca movida para cima da árvore de sessões (abaixo dos botões)
- Busca expande árvore automaticamente e recolhe ao limpar
- Chave privada SSH: permissões corrigidas automaticamente (chmod 600) ao conectar
- Editar/excluir sessão ou pasta preserva estado expandido da árvore

## v1.0.3 (2026-04-21)
### Melhorias
- Busca agora filtra corretamente: mostra apenas sessões que batem e esconde pastas sem resultado

## v1.1.0 (2026-04-21)
### Melhorias
- RDP agora abre embutido em aba dentro do BenderRemote via rdesktop + XEmbed
- Suporte a dominio no username (dominio\usuario ou dominio/usuario)
- Tab RDP fecha automaticamente quando a sessão termina
- Clipboard compartilhado entre RDP e desktop local

## v1.1.1 (2026-04-21)
### Correções
- Corrigido crash "GtkSocket only works under X11" no Wayland
- App agora força backend X11 (XWayland) para compatibilidade com XEmbed/rdesktop

## v1.1.2 (2026-04-21)
### Correcoes
- Removido GDK_BACKEND=x11 que travava o app no Wayland
- RDP volta a usar xfreerdp3 em janela separada (XEmbed nao suportado no Wayland)
- Tab RDP mostra status e botao "Trazer para frente"
- Tab fecha automaticamente quando xfreerdp3 encerra

## v1.2.0 (2026-04-21)
### Novidades
- Cor da aba: clique direito na aba para escolher entre 8 cores
- Renomear aba: duplo clique no titulo da aba ou clique direito -> Renomear
- Importar agora abre dialogo de formato: MobaXterm, CSV, RDM XML
- Importacao CSV suporta colunas Name/Host/Protocol/Port/Username/Password/Group
- Importacao RDM XML suporta arquivo gerado pelo Remote Desktop Manager

## v1.2.1 (2026-04-21)
### Correcoes
- Corrigido nome da aba aparecendo como "..." ao abrir sessao
- Corrigido clique direito e duplo clique nao funcionando na aba
- EventBox adicionado para capturar eventos do mouse no label da aba

## v1.2.2 (2026-04-21)
### Correcoes
- Nome da aba exibido corretamente (sem "...")
- Cor da aba desativada por padrao, aplicada somente quando o usuario escolher
- Clique direito e duplo clique funcionando via Overlay + EventBox

## v1.2.4 (2026-04-21)
### Correcoes e melhorias
- Removida lupa duplicada no campo de busca
- Adicionado "Renomear" no menu de contexto da sessao (clique direito na arvore)
- Menu de contexto reorganizado com separadores

## v1.3.0 (2026-04-21)
### Novidades
- Mascote robo estilo Futurama + terminal como icone e imagem de boas-vindas
- Tela de inicio renovada com nome, versao, autor e instrucoes
- Icone personalizado na barra de titulo e taskbar

## v1.3.1 (2026-04-21)
### Correcoes
- IP da empresa removido do mascote, substituido por IP aleatorio
- Mascote agora e responsivo - se ajusta conforme o tamanho da janela (via librsvg)
- Dependencia gir1.2-rsvg-2.0 adicionada ao install.sh

## v1.3.2 (2026-04-21)
### Melhorias
- Nova aba ganha foco automaticamente ao abrir
- Cor da aba: paleta completa via seletor de cores do sistema (qualquer cor)
- Menu da aba: opcoes "Close tab", "Close other tabs", "Close all tabs"

## v1.3.3 (2026-04-21)
### Melhorias
- Tela de inicio: robo grande responsivo na esquerda, painel terminal na direita
- Painel terminal estilo shell com comandos e respostas coloridas
- Layout lado a lado que se ajusta com o tamanho da janela

## v1.4.0 (2026-04-21)
### Melhorias
- Tela de inicio: mascote animado ocupa toda a area disponivel
- Mascote se redimensiona com a janela mantendo proporcao
- Animacoes: olhos se movem, antena pulsa, cursor pisca, barras do peito animadas

## v1.4.1 (2026-04-21)
### Melhorias
- Animacoes implementadas via Cairo (nao dependem do librsvg para animar)
- Olhos se movem suavemente com interpolacao
- Cursor pisca em tempo real
- Antena pulsa, barras do peito animadas
- Robo menor a esquerda, terminal maior a direita

## v1.4.2 (2026-04-21)
### Correcoes
- Removidas animacoes (incompativel com librsvg)
- Braco do robo corrigido - nao sobrepoe o terminal
- Fundo da tela de inicio em creme suave (#fdf8f0)
- Texto atualizado: "Gerenciador de conexoes para Linux | SSH e RDP"

## v1.4.3 (2026-04-21)
### Correcoes
- Corrigido AttributeError: _make_tab_label havia sido removido acidentalmente

## v1.4.5 (2026-04-21)
### Melhorias
- Instalador completo: icone no menu, area de trabalho e comando no terminal
- Icones em 3 tamanhos: 48x48, 128x128, 256x256
- Atalho .desktop com icone personalizado do robo
- Comando "benderremote" disponivel no terminal apos instalar
