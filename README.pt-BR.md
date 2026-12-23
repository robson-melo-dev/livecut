<h1 align="center">livecut ✂️</h1>

<p align="center">
  <strong>Transforme uma live ou podcast de 2 horas em shorts e cortes longos prontos para postar, 100% no seu PC, sem API e sem assinatura.</strong><br>
  Legendas palavra a palavra · reenquadramento 9:16 no rosto · jump cut · thumbnails A/B · capítulos · textos de publicação
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>Português</strong>
</p>

<p align="center">
  <img src="docs/demo.gif" alt="Demo do livecut: entrevista original 16:9 à esquerda e o short vertical gerado, com gancho, card e legendas palavra a palavra, à direita" width="100%">
  <br><sub>Entrevista de 17 minutos → 2 shorts, renderizados na CPU de um notebook. Fonte: <a href="https://commons.wikimedia.org/wiki/File:Ward_Cunningham,_Inventor_of_the_Wiki.webm">“Ward Cunningham, Inventor of the Wiki”</a>, de Vgrigas, <a href="https://creativecommons.org/licenses/by-sa/3.0/deed.pt_BR">CC BY-SA 3.0</a>. O GIF da demo segue a mesma licença.</sub>
</p>

---

Ferramentas de cortes com IA cobram mensalidade, sobem seus vídeos para servidores de terceiros e decidem por você o que é "viral". O **livecut** roda na sua máquina: o Whisper transcreve localmente, as escolhas editoriais ficam em arquivos JSON simples que você (ou o Claude Code) escreve, e o CLI renderiza tudo.

## O que ele entrega

| Saída | Detalhes |
|---|---|
| **Shorts verticais** (30–75 s) | 9:16 centrado no rosto, gancho animado, legendas palavra a palavra com destaque |
| **Cortes longos** (8–20 min) | Jump cut, punch-in alternado de 1,2×, teaser e título animado |
| **Cards de contexto** | Nomes, siglas e números com animação |
| **Thumbnails** | Variações A/B 1280×720 com o apresentador recortado |
| **Kit de publicação** | Capítulos no tempo final, legendas `.srt`, `PUBLISH.md` com títulos e descrições |

## Instalação

Python 3.10+. O ffmpeg já vem incluído.

```bash
pip install "livecut-cli[download] @ git+https://github.com/robson-melo-dev/livecut"
```

### Com o Claude Code (recomendado)

```bash
claude plugin marketplace add robson-melo-dev/livecut
claude plugin install livecut@livecut
```

(Ou copie a skill manualmente: `git clone https://github.com/robson-melo-dev/livecut && bash livecut/scripts/install-skill.sh`.)

Depois é só pedir:

> faça 5 shorts e 1 corte longo de `~/videos/episodio-12.mp4`

O idioma é detectado automaticamente (use `--lang pt` para forçar). As regras de retenção usadas para escolher os trechos estão em [`SKILL.md`](plugin/skills/livecut/SKILL.md).

## Uso (CLI)

```bash
livecut -p ep12 init episodio-12.mp4 --names "Nome do Host, Nome do Canal"
livecut -p ep12 outline | head -n 40
livecut -p ep12 lines 1200 1270
livecut -p ep12 all
```

**Desempenho (CPU):** cerca de 1 min de transcrição por minuto de vídeo; cada short leva de 3 a 6 min.

## Uso responsável

Corte apenas conteúdo seu ou com autorização, e dê crédito ao criador original.

## Apoie

- ⭐ Dê uma estrela no repositório.
- 💖 [GitHub Sponsors](https://github.com/sponsors/robson-melo-dev)
- 🇧🇷 Pix pelo [LivePix](https://livepix.gg/asaventurasderobson)

## Autor

Feito por **Robson Melo de Souza**, dev fullstack focado em automação com IA e ferramentas de vídeo. Aberto a projetos e contratos remotos: [LinkedIn](https://www.linkedin.com/in/robsonthedev/).

## Licença

[MIT](LICENSE). Fontes e modelos incluídos mantêm as próprias licenças: veja [NOTICE.md](NOTICE.md).
