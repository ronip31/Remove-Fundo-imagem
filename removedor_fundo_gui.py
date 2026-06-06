"""
Interface gráfica melhorada para o Removedor de Fundo.

Execute:
python removedor_fundo_gui.py

Recursos:
- Visual mais organizado.
- Explicação dos modelos na tela.
- Recomendação automática conforme o modelo selecionado.
- Opção de PNG transparente, WebP lossless ou JPEG com fundo sólido.
- Alpha matting para melhorar bordas/cabelos.
"""

from __future__ import annotations

import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Optional, Tuple

from PIL import Image, ImageOps
from rembg import remove, new_session


MODEL_INFO = {
    "isnet-general-use": {
        "titulo": "Uso geral avançado",
        "melhor_para": "Produtos, objetos, animais, imagens variadas e uso geral.",
        "descricao": "Boa escolha como padrão geral. Costuma entregar recortes mais modernos em imagens comuns.",
        "velocidade": "Média",
        "precisao": "Alta",
        "recomendacao": "Recomendado como padrão para produtos, objetos e imagens variadas.",
    },
    "u2net": {
        "titulo": "Uso geral clássico",
        "melhor_para": "Imagens variadas, objetos e cenários simples.",
        "descricao": "Modelo geral tradicional do rembg. Boa compatibilidade e resultado estável.",
        "velocidade": "Média",
        "precisao": "Boa",
        "recomendacao": "Use quando quiser uma opção geral estável e compatível.",
    },
    "u2net_human_seg": {
        "titulo": "Pessoas e retratos",
        "melhor_para": "Pessoas, rosto, corpo humano, fotos de perfil e retratos.",
        "descricao": "Modelo especializado em segmentação humana. Não é o ideal para produtos ou objetos.",
        "velocidade": "Média",
        "precisao": "Alta para pessoas",
        "recomendacao": "Use quando a imagem principal for uma pessoa.",
    },
    "u2netp": {
        "titulo": "Modelo leve e rápido",
        "melhor_para": "Computadores mais fracos, testes rápidos e processamento em lote.",
        "descricao": "Versão menor e mais leve do u2net. É mais rápida, mas pode perder precisão nas bordas.",
        "velocidade": "Alta",
        "precisao": "Média",
        "recomendacao": "Use quando velocidade for mais importante que perfeição no recorte.",
    },
}


def parse_hex_color(value: str) -> Optional[Tuple[int, int, int, int]]:
    value = value.strip()

    if value in {"Transparente", "transparent", ""}:
        return None

    presets = {
        "Branco": "#FFFFFF",
        "Preto": "#000000",
        "Cinza claro": "#F2F2F2",
    }

    value = presets.get(value, value)

    if value.startswith("#"):
        value = value[1:]

    if len(value) != 6:
        raise ValueError("Cor inválida. Use o formato #FFFFFF.")

    return (
        int(value[0:2], 16),
        int(value[2:4], 16),
        int(value[4:6], 16),
        255,
    )


def apply_background(image: Image.Image, background: Optional[Tuple[int, int, int, int]]) -> Image.Image:
    image = image.convert("RGBA")

    if background is None:
        return image

    canvas = Image.new("RGBA", image.size, background)
    canvas.alpha_composite(image)
    return canvas.convert("RGB")


class RemovedorFundoGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Removedor de Fundo de Imagens")
        self.root.geometry("860x610")
        self.root.minsize(860, 610)

        self.input_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self.model_var = tk.StringVar(value="isnet-general-use")
        self.alpha_var = tk.BooleanVar(value=True)
        self.post_process_var = tk.BooleanVar(value=False)
        self.format_var = tk.StringVar(value="PNG transparente")
        self.background_var = tk.StringVar(value="Transparente")
        self.status_var = tk.StringVar(value="Selecione uma imagem para começar.")
        self.size_var = tk.StringVar(value="Tamanho original: -")
        self.model_title_var = tk.StringVar()
        self.model_best_var = tk.StringVar()
        self.model_desc_var = tk.StringVar()
        self.model_speed_var = tk.StringVar()
        self.model_precision_var = tk.StringVar()
        self.model_recommend_var = tk.StringVar()

        self._configure_style()
        self._build_ui()
        self.update_model_info()

    def _configure_style(self) -> None:
        self.root.configure(bg="#F5F7FB")

        style = ttk.Style()
        style.theme_use("clam")

        style.configure("Root.TFrame", background="#F5F7FB")
        style.configure("Card.TFrame", background="#FFFFFF", relief="flat")
        style.configure("Header.TLabel", background="#F5F7FB", foreground="#1F2937", font=("Segoe UI", 18, "bold"))
        style.configure("SubHeader.TLabel", background="#F5F7FB", foreground="#6B7280", font=("Segoe UI", 10))
        style.configure("CardTitle.TLabel", background="#FFFFFF", foreground="#111827", font=("Segoe UI", 11, "bold"))
        style.configure("Text.TLabel", background="#FFFFFF", foreground="#374151", font=("Segoe UI", 9))
        style.configure("Muted.TLabel", background="#FFFFFF", foreground="#6B7280", font=("Segoe UI", 9))
        style.configure("Success.TLabel", background="#FFFFFF", foreground="#047857", font=("Segoe UI", 9, "bold"))
        style.configure("TButton", font=("Segoe UI", 9), padding=7)
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=10)
        style.configure("TCheckbutton", background="#FFFFFF", foreground="#374151", font=("Segoe UI", 9))
        style.configure("TCombobox", padding=4)
        style.configure("Horizontal.TProgressbar", thickness=10)

    def _card(self, parent: tk.Widget, row: int, column: int, **grid_kwargs) -> ttk.Frame:
        frame = ttk.Frame(parent, style="Card.TFrame", padding=16)
        frame.grid(row=row, column=column, sticky="nsew", padx=10, pady=10, **grid_kwargs)
        return frame

    def _build_ui(self) -> None:
        root_frame = ttk.Frame(self.root, style="Root.TFrame", padding=18)
        root_frame.pack(fill="both", expand=True)

        root_frame.columnconfigure(0, weight=1)
        root_frame.columnconfigure(1, weight=1)
        root_frame.rowconfigure(2, weight=1)

        ttk.Label(root_frame, text="Removedor de Fundo", style="Header.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(
            root_frame,
            text="Remova o fundo mantendo a resolução original. Para maior qualidade, use PNG transparente e alpha matting.",
            style="SubHeader.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 12))

        file_card = self._card(root_frame, 2, 0)
        model_card = self._card(root_frame, 2, 1)
        options_card = self._card(root_frame, 3, 0)
        action_card = self._card(root_frame, 3, 1)

        self._build_file_card(file_card)
        self._build_model_card(model_card)
        self._build_options_card(options_card)
        self._build_action_card(action_card)

    def _build_file_card(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(0, weight=1)

        ttk.Label(parent, text="1. Arquivos", style="CardTitle.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")

        ttk.Label(parent, text="Imagem de entrada", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(14, 4))
        ttk.Entry(parent, textvariable=self.input_var).grid(row=2, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(parent, text="Selecionar", command=self.select_input).grid(row=2, column=1, sticky="e")

        ttk.Label(parent, text="Arquivo de saída", style="Muted.TLabel").grid(row=3, column=0, sticky="w", pady=(14, 4))
        ttk.Entry(parent, textvariable=self.output_var).grid(row=4, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(parent, text="Salvar como", command=self.select_output).grid(row=4, column=1, sticky="e")

        ttk.Label(parent, textvariable=self.size_var, style="Text.TLabel").grid(row=5, column=0, columnspan=2, sticky="w", pady=(14, 0))

    def _build_model_card(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(0, weight=1)

        ttk.Label(parent, text="2. Modelo de IA", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")

        combo = ttk.Combobox(
            parent,
            textvariable=self.model_var,
            values=list(MODEL_INFO.keys()),
            state="readonly",
        )
        combo.grid(row=1, column=0, sticky="ew", pady=(14, 8))
        combo.bind("<<ComboboxSelected>>", lambda event: self.update_model_info())

        ttk.Label(parent, textvariable=self.model_title_var, style="CardTitle.TLabel").grid(row=2, column=0, sticky="w", pady=(8, 2))
        ttk.Label(parent, textvariable=self.model_best_var, style="Text.TLabel", wraplength=360).grid(row=3, column=0, sticky="w", pady=2)
        ttk.Label(parent, textvariable=self.model_desc_var, style="Muted.TLabel", wraplength=360).grid(row=4, column=0, sticky="w", pady=2)

        info_grid = ttk.Frame(parent, style="Card.TFrame")
        info_grid.grid(row=5, column=0, sticky="ew", pady=(12, 2))
        info_grid.columnconfigure(0, weight=1)
        info_grid.columnconfigure(1, weight=1)

        ttk.Label(info_grid, textvariable=self.model_speed_var, style="Text.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(info_grid, textvariable=self.model_precision_var, style="Text.TLabel").grid(row=0, column=1, sticky="w")

        ttk.Label(parent, textvariable=self.model_recommend_var, style="Success.TLabel", wraplength=360).grid(
            row=6, column=0, sticky="w", pady=(12, 0)
        )

    def _build_options_card(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(0, weight=1)

        ttk.Label(parent, text="3. Qualidade e saída", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")

        ttk.Checkbutton(
            parent,
            text="Usar alpha matting: melhora bordas, cabelo, pelos e detalhes finos",
            variable=self.alpha_var,
        ).grid(row=1, column=0, sticky="w", pady=(14, 6))

        ttk.Checkbutton(
            parent,
            text="Pós-processar máscara: pode corrigir pequenos ruídos em algumas imagens",
            variable=self.post_process_var,
        ).grid(row=2, column=0, sticky="w", pady=6)

        ttk.Label(parent, text="Formato de saída", style="Muted.TLabel").grid(row=3, column=0, sticky="w", pady=(14, 4))
        format_combo = ttk.Combobox(
            parent,
            textvariable=self.format_var,
            values=["PNG transparente", "WebP lossless", "JPEG com fundo"],
            state="readonly",
        )
        format_combo.grid(row=4, column=0, sticky="ew")
        format_combo.bind("<<ComboboxSelected>>", lambda event: self.update_output_suggestion())

        ttk.Label(parent, text="Fundo", style="Muted.TLabel").grid(row=5, column=0, sticky="w", pady=(14, 4))
        background_combo = ttk.Combobox(
            parent,
            textvariable=self.background_var,
            values=["Transparente", "Branco", "Preto", "Cinza claro", "#FFFFFF"],
        )
        background_combo.grid(row=6, column=0, sticky="ew")

        ttk.Label(
            parent,
            text="Dica: PNG transparente é a melhor opção para não perder qualidade e manter transparência.",
            style="Muted.TLabel",
            wraplength=380,
        ).grid(row=7, column=0, sticky="w", pady=(14, 0))

    def _build_action_card(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(0, weight=1)

        ttk.Label(parent, text="4. Processamento", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")

        self.progress = ttk.Progressbar(parent, mode="indeterminate", style="Horizontal.TProgressbar")
        self.progress.grid(row=1, column=0, sticky="ew", pady=(18, 10))

        ttk.Button(parent, text="Remover fundo", style="Primary.TButton", command=self.run_thread).grid(
            row=2, column=0, sticky="ew", pady=(6, 12)
        )

        ttk.Label(parent, textvariable=self.status_var, style="Text.TLabel", wraplength=360).grid(
            row=3, column=0, sticky="w"
        )

        ttk.Label(
            parent,
            text=(
                "Sugestão rápida:\n"
                "• Produtos/objetos: isnet-general-use\n"
                "• Pessoas: u2net_human_seg\n"
                "• Mais rápido: u2netp\n"
                "• Mais compatível: u2net"
            ),
            style="Muted.TLabel",
            wraplength=360,
        ).grid(row=4, column=0, sticky="w", pady=(18, 0))

    def update_model_info(self) -> None:
        info = MODEL_INFO[self.model_var.get()]

        self.model_title_var.set(info["titulo"])
        self.model_best_var.set(f"Melhor para: {info['melhor_para']}")
        self.model_desc_var.set(info["descricao"])
        self.model_speed_var.set(f"Velocidade: {info['velocidade']}")
        self.model_precision_var.set(f"Precisão: {info['precisao']}")
        self.model_recommend_var.set(info["recomendacao"])

    def select_input(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Selecione uma imagem",
            filetypes=[
                ("Imagens", "*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff"),
                ("Todos os arquivos", "*.*"),
            ],
        )

        if not file_path:
            return

        self.input_var.set(file_path)

        input_path = Path(file_path)
        suggested = input_path.with_name(f"{input_path.stem}_sem_fundo.png")
        self.output_var.set(str(suggested))
        self.format_var.set("PNG transparente")
        self.background_var.set("Transparente")

        try:
            with Image.open(input_path) as image:
                self.size_var.set(f"Tamanho original: {image.width} x {image.height}px")
        except Exception:
            self.size_var.set("Tamanho original: não foi possível ler a imagem")

    def select_output(self) -> None:
        selected_format = self.format_var.get()

        if selected_format == "WebP lossless":
            extension = ".webp"
            filetypes = [("WebP", "*.webp")]
        elif selected_format == "JPEG com fundo":
            extension = ".jpg"
            filetypes = [("JPEG", "*.jpg *.jpeg")]
        else:
            extension = ".png"
            filetypes = [("PNG transparente", "*.png")]

        file_path = filedialog.asksaveasfilename(
            title="Salvar imagem sem fundo",
            defaultextension=extension,
            filetypes=filetypes,
        )

        if file_path:
            self.output_var.set(file_path)

    def update_output_suggestion(self) -> None:
        input_path = Path(self.input_var.get()) if self.input_var.get() else None

        if not input_path:
            return

        if self.format_var.get() == "WebP lossless":
            suffix = ".webp"
        elif self.format_var.get() == "JPEG com fundo":
            suffix = ".jpg"
            if self.background_var.get() == "Transparente":
                self.background_var.set("Branco")
        else:
            suffix = ".png"

        self.output_var.set(str(input_path.with_name(f"{input_path.stem}_sem_fundo{suffix}")))

    def run_thread(self) -> None:
        thread = threading.Thread(target=self.remove_background, daemon=True)
        thread.start()

    def remove_background(self) -> None:
        input_path = Path(self.input_var.get())
        output_path = Path(self.output_var.get())

        if not input_path.exists():
            messagebox.showerror("Erro", "Selecione uma imagem de entrada válida.")
            return

        if not str(output_path):
            messagebox.showerror("Erro", "Informe o arquivo de saída.")
            return

        try:
            selected_format = self.format_var.get()

            if selected_format == "JPEG com fundo" and self.background_var.get() == "Transparente":
                self.background_var.set("Branco")

            background = parse_hex_color(self.background_var.get())

            self.progress.start(12)
            self.status_var.set("Carregando modelo de IA...")
            self.root.update_idletasks()

            session = new_session(self.model_var.get())

            image = Image.open(input_path)
            original_info = dict(image.info)
            image = ImageOps.exif_transpose(image)

            if image.mode not in {"RGB", "RGBA"}:
                image = image.convert("RGBA")

            self.status_var.set("Removendo fundo da imagem...")
            self.root.update_idletasks()

            result = remove(
                image,
                session=session,
                alpha_matting=self.alpha_var.get(),
                alpha_matting_foreground_threshold=240,
                alpha_matting_background_threshold=10,
                alpha_matting_erode_size=10,
                post_process_mask=self.post_process_var.get(),
            )

            final_image = result.convert("RGBA")

            output_path.parent.mkdir(parents=True, exist_ok=True)

            save_kwargs = {}

            if "icc_profile" in original_info:
                save_kwargs["icc_profile"] = original_info["icc_profile"]

            if "dpi" in original_info:
                save_kwargs["dpi"] = original_info["dpi"]

            if selected_format == "WebP lossless":
                final_image = apply_background(final_image, background)
                final_image.save(output_path, format="WEBP", lossless=True, quality=100, method=6, **save_kwargs)

            elif selected_format == "JPEG com fundo":
                final_image = apply_background(final_image, background or (255, 255, 255, 255))
                final_image.save(output_path, format="JPEG", quality=100, subsampling=0, optimize=True, **save_kwargs)

            else:
                final_image = apply_background(final_image, background)
                final_image.save(output_path, format="PNG", optimize=True, compress_level=6, **save_kwargs)

            self.status_var.set(f"Concluído: {output_path}")
            messagebox.showinfo("Sucesso", "Imagem sem fundo salva com sucesso.")

        except ValueError as exc:
            self.status_var.set("Erro de configuração.")
            messagebox.showerror("Erro", str(exc))

        except Exception as exc:
            self.status_var.set("Erro ao processar imagem.")
            messagebox.showerror("Erro", str(exc))

        finally:
            self.progress.stop()


if __name__ == "__main__":
    app = tk.Tk()
    RemovedorFundoGUI(app)
    app.mainloop()
