# Removedor de Fundo de Imagens em Python

Projeto completo para remover fundo de imagens mantendo a resolução original e evitando perda de qualidade por recompressão.

## O que este projeto faz

- Remove fundo com IA usando `rembg`.
- Mantém a resolução original da imagem.
- Exporta em PNG com transparência, formato recomendado para não perder qualidade.
- Suporta processamento de arquivo único ou pasta inteira.
- Suporta alpha matting para melhorar bordas, cabelo, pelos e transparências.
- Preserva metadados básicos quando possível, como DPI e perfil ICC.
- Permite fundo transparente, branco, preto ou cor personalizada.
- Permite exportar PNG, WebP lossless ou JPEG com fundo sólido.

## Requisitos

Use Python 3.11, 3.12 ou 3.13.

## Instalação

No Windows PowerShell, dentro da pasta do projeto:

```bash
python -m venv .venv
```

```bash
.venv\Scripts\activate
```

```bash
pip install -r requirements.txt
```

No Linux/macOS:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

## Uso básico

Remover o fundo de uma imagem e salvar em PNG transparente:

```bash
python removedor_fundo.py imagem.jpg saida.png
```

## Melhor qualidade nas bordas

Use alpha matting:

```bash
python removedor_fundo.py imagem.jpg saida.png --alpha-matting
```

## Processar uma pasta inteira

```bash
python removedor_fundo.py ./entrada ./saida --recursive --alpha-matting
```

## Fundo branco

```bash
python removedor_fundo.py imagem.jpg saida.png --background "#FFFFFF"
```

## Fundo preto

```bash
python removedor_fundo.py imagem.jpg saida.png --background "#000000"
```

## Exportar em WebP lossless

```bash
python removedor_fundo.py imagem.jpg saida.webp --format webp
```

## Escolher modelo

Modelo geral de boa qualidade:

```bash
python removedor_fundo.py imagem.jpg saida.png --model isnet-general-use --alpha-matting
```

Modelo para pessoas:

```bash
python removedor_fundo.py pessoa.jpg pessoa_sem_fundo.png --model u2net_human_seg --alpha-matting
```

Modelo mais leve, mais rápido e menos pesado:

```bash
python removedor_fundo.py imagem.jpg saida.png --model u2netp
```

## Observações importantes sobre qualidade

Para não perder qualidade por compressão, use PNG.  
JPEG não suporta transparência e sempre aplica compressão com perda. Este projeto só salva JPEG quando você define um fundo sólido.

O programa não redimensiona a imagem por padrão. A imagem de saída mantém o mesmo tamanho da entrada.

Na primeira execução, o modelo de IA pode ser baixado automaticamente para a pasta de cache do `rembg`.


## Interface gráfica melhorada

Execute:

```bash
python removedor_fundo_gui.py
```

A interface agora mostra uma explicação para cada modelo:

| Modelo | Uso recomendado |
|---|---|
| `isnet-general-use` | Produtos, objetos, animais e imagens variadas |
| `u2net` | Uso geral clássico e compatível |
| `u2net_human_seg` | Pessoas, retratos e fotos de perfil |
| `u2netp` | Processamento mais rápido em computadores fracos |

Recomendação prática:

- Para produtos e objetos, use `isnet-general-use`.
- Para pessoas, use `u2net_human_seg`.
- Para velocidade, use `u2netp`.
- Para compatibilidade geral, use `u2net`.

Para melhor qualidade, deixe marcada a opção **Usar alpha matting** e salve em **PNG transparente**.
