# BenderRemote

**Gerenciador de conexões SSH e RDP para Linux**  
Desenvolvido por Sergio Luiz Bender

---

## O que é

BenderRemote é um gerenciador de conexões remotas nativo para Linux, inspirado no MobaXterm e mRemoteNG. Permite organizar centenas de conexões SSH e RDP em pastas e subpastas, com terminal embutido.

## Funcionalidades

- Terminal SSH embutido em abas
- Conexão RDP via xfreerdp3
- Árvore de pastas e subpastas ilimitada
- Importar sessões do MobaXterm (.mxtsessions), CSV e RDM XML
- Busca em tempo real por nome/host
- Cores e renomear abas abertas
- Banco de dados local SQLite (~/.benderremote/)

## Instalação

### Requisitos
- Ubuntu 24.04+ ou derivados
- Python 3.10+

### Instalar

```bash
# Clonar o repositório
git clone https://github.com/thelastbender/benderremote
cd benderremote
chmod +x install.sh
./install.sh
```

Após a instalação o BenderRemote aparece no menu de aplicativos e na área de trabalho.

### Atualizar

```bash
cd ~/benderremote
git pull
./install.sh
```

O banco de dados com suas sessões é preservado nas atualizações.

## Uso rápido

- **Duplo clique** na sessão → conectar
- **Botão direito** na sessão → renomear, editar, excluir
- **Botão direito** na aba aberta → mudar cor, renomear, fechar
- **Importar** → importa sessões do MobaXterm, CSV ou RDM XML

## Licença

MIT — use, modifique e distribua à vontade.
