from __future__ import annotations

import contextlib
import os
import queue
import threading
import time
from argparse import Namespace
from pathlib import Path
from tkinter import filedialog, messagebox
import tkinter as tk
from tkinter import ttk

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from faster_whisper import WhisperModel

from transcribir import write_outputs


APP_DIR = Path(__file__).resolve().parent
AUDIO_TYPES = (
    ("Audios", "*.mp3 *.m4a *.wav *.ogg *.flac *.aac *.wma *.mp4"),
    ("Todos los archivos", "*.*"),
)


class QueueWriter:
    def __init__(self, output_queue: queue.Queue[tuple[str, str]]) -> None:
        self.output_queue = output_queue

    def write(self, text: str) -> int:
        if text:
            self.output_queue.put(("log", text))
        return len(text)

    def flush(self) -> None:
        return None


class TranscriptionApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Grabadora - transcripcion local")
        self.geometry("980x680")
        self.minsize(820, 560)

        self.output_queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self.audio_files: list[Path] = []
        self.worker: threading.Thread | None = None

        self.model_var = tk.StringVar(value="small")
        self.language_var = tk.StringVar(value="es")
        self.device_var = tk.StringVar(value="cpu")
        self.compute_var = tk.StringVar(value="int8")
        self.output_dir_var = tk.StringVar(value=str(APP_DIR / "transcripciones"))
        self.vad_var = tk.BooleanVar(value=True)
        self.beam_var = tk.IntVar(value=5)
        self.status_var = tk.StringVar(value="Listo")

        self._configure_style()
        self._build_ui()
        self.after(150, self._poll_queue)

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#f6f7f9")
        style.configure("TLabel", background="#f6f7f9", foreground="#172026")
        style.configure("Title.TLabel", font=("Segoe UI", 17, "bold"))
        style.configure("Hint.TLabel", foreground="#53606b")
        style.configure("TButton", padding=(10, 6))
        style.configure("Accent.TButton", padding=(14, 8))

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=18)
        root.pack(fill=tk.BOTH, expand=True)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(2, weight=1)

        header = ttk.Frame(root)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.columnconfigure(0, weight=1)

        ttk.Label(header, text="Grabadora", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            header,
            text="Transcribe audios largos con Whisper en tu computador.",
            style="Hint.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))
        ttk.Button(header, text="Abrir salida", command=self._open_output_dir).grid(row=0, column=1, rowspan=2, sticky="e")

        controls = ttk.Frame(root)
        controls.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        controls.columnconfigure(0, weight=1)
        controls.columnconfigure(1, weight=1)

        files_box = ttk.LabelFrame(controls, text="Audios", padding=12)
        files_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        files_box.columnconfigure(0, weight=1)
        files_box.rowconfigure(1, weight=1)

        file_buttons = ttk.Frame(files_box)
        file_buttons.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Button(file_buttons, text="Elegir audios", command=self._choose_files).pack(side=tk.LEFT)
        ttk.Button(file_buttons, text="Quitar", command=self._remove_selected).pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(file_buttons, text="Limpiar", command=self._clear_files).pack(side=tk.LEFT, padx=(8, 0))

        list_frame = ttk.Frame(files_box)
        list_frame.grid(row=1, column=0, sticky="nsew")
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        self.files_list = tk.Listbox(
            list_frame,
            height=8,
            activestyle="none",
            borderwidth=1,
            highlightthickness=1,
            selectmode=tk.EXTENDED,
        )
        self.files_list.grid(row=0, column=0, sticky="nsew")
        file_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.files_list.yview)
        file_scroll.grid(row=0, column=1, sticky="ns")
        self.files_list.configure(yscrollcommand=file_scroll.set)

        settings = ttk.LabelFrame(controls, text="Opciones", padding=12)
        settings.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        settings.columnconfigure(1, weight=1)

        self._add_combo(settings, "Modelo", self.model_var, ("tiny", "base", "small", "medium", "large-v3"), 0)
        self._add_combo(settings, "Idioma", self.language_var, ("es", "en", "pt", "fr", "auto"), 1)
        self._add_combo(settings, "Dispositivo", self.device_var, ("auto", "cpu", "cuda"), 2)
        self._add_combo(settings, "Calculo", self.compute_var, ("int8", "float16", "int8_float16", "float32"), 3)

        ttk.Label(settings, text="Beam").grid(row=4, column=0, sticky="w", pady=5)
        ttk.Spinbox(settings, from_=1, to=10, textvariable=self.beam_var, width=8).grid(row=4, column=1, sticky="w", pady=5)
        ttk.Checkbutton(settings, text="Filtrar silencios", variable=self.vad_var).grid(row=5, column=0, columnspan=2, sticky="w", pady=(5, 0))

        output_row = ttk.Frame(root)
        output_row.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        output_row.columnconfigure(1, weight=1)
        ttk.Label(output_row, text="Salida").grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Entry(output_row, textvariable=self.output_dir_var).grid(row=0, column=1, sticky="ew")
        ttk.Button(output_row, text="Elegir", command=self._choose_output_dir).grid(row=0, column=2, sticky="e", padx=(8, 0))

        log_box = ttk.LabelFrame(root, text="Avance", padding=12)
        log_box.grid(row=3, column=0, sticky="nsew")
        root.rowconfigure(3, weight=1)
        log_box.columnconfigure(0, weight=1)
        log_box.rowconfigure(0, weight=1)

        self.log_text = tk.Text(
            log_box,
            wrap=tk.WORD,
            height=12,
            state=tk.DISABLED,
            borderwidth=1,
            highlightthickness=1,
            font=("Consolas", 10),
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")
        log_scroll = ttk.Scrollbar(log_box, orient=tk.VERTICAL, command=self.log_text.yview)
        log_scroll.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=log_scroll.set)

        footer = ttk.Frame(root)
        footer.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        footer.columnconfigure(0, weight=1)
        ttk.Label(footer, textvariable=self.status_var, style="Hint.TLabel").grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(footer, mode="indeterminate", length=180)
        self.progress.grid(row=0, column=1, sticky="e", padx=(8, 12))
        self.start_button = ttk.Button(footer, text="Iniciar transcripcion", style="Accent.TButton", command=self._start)
        self.start_button.grid(row=0, column=2, sticky="e")

    def _add_combo(
        self,
        parent: ttk.Frame,
        label: str,
        variable: tk.StringVar,
        values: tuple[str, ...],
        row: int,
    ) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=5)
        combo = ttk.Combobox(parent, textvariable=variable, values=values, state="readonly")
        combo.grid(row=row, column=1, sticky="ew", pady=5)

    def _choose_files(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Elegir audios",
            initialdir=str(APP_DIR / "audios"),
            filetypes=AUDIO_TYPES,
        )
        for raw_path in paths:
            path = Path(raw_path)
            if path not in self.audio_files:
                self.audio_files.append(path)
        self._refresh_files()

    def _remove_selected(self) -> None:
        selected = set(self.files_list.curselection())
        self.audio_files = [path for index, path in enumerate(self.audio_files) if index not in selected]
        self._refresh_files()

    def _clear_files(self) -> None:
        self.audio_files.clear()
        self._refresh_files()

    def _refresh_files(self) -> None:
        self.files_list.delete(0, tk.END)
        for path in self.audio_files:
            self.files_list.insert(tk.END, str(path))
        self.status_var.set(f"{len(self.audio_files)} audio(s) seleccionado(s)")

    def _choose_output_dir(self) -> None:
        path = filedialog.askdirectory(
            title="Elegir carpeta de salida",
            initialdir=self.output_dir_var.get(),
        )
        if path:
            self.output_dir_var.set(path)

    def _open_output_dir(self) -> None:
        output_dir = Path(self.output_dir_var.get()).expanduser()
        output_dir.mkdir(parents=True, exist_ok=True)
        os.startfile(output_dir)

    def _start(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        if not self.audio_files:
            messagebox.showwarning("Faltan audios", "Elige al menos un archivo de audio.")
            return

        output_dir = Path(self.output_dir_var.get()).expanduser()
        if not str(output_dir).strip():
            messagebox.showwarning("Falta salida", "Elige una carpeta de salida.")
            return

        self._set_running(True)
        self._clear_log()
        self._append_log("Preparando transcripcion...\n")
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        model_name = self.model_var.get()

        options = Namespace(
            language=None if self.language_var.get() == "auto" else self.language_var.get(),
            task="transcribe",
            beam_size=int(self.beam_var.get()),
            vad=self.vad_var.get(),
            output_suffix=f".{model_name}.{timestamp}",
        )
        audio_files = list(self.audio_files)

        self.worker = threading.Thread(
            target=self._run_transcription,
            args=(
                audio_files,
                output_dir,
                model_name,
                self.device_var.get(),
                self.compute_var.get(),
                options,
            ),
            daemon=True,
        )
        self.worker.start()

    def _run_transcription(
        self,
        audio_files: list[Path],
        output_dir: Path,
        model_name: str,
        device: str,
        compute_type: str,
        options: Namespace,
    ) -> None:
        writer = QueueWriter(self.output_queue)
        try:
            with contextlib.redirect_stdout(writer), contextlib.redirect_stderr(writer):
                print(f"Cargando modelo '{model_name}' en device='{device}'...")
                print("La primera vez puede tardar mientras se descarga el modelo.\n")
                model = WhisperModel(model_name, device=device, compute_type=compute_type)
                print("Modelo cargado. Empezando con los audios seleccionados.\n")
                for audio_path in audio_files:
                    write_outputs(audio_path, output_dir, model, options)
            self.output_queue.put(("done", "Transcripcion terminada."))
        except Exception as exc:
            self.output_queue.put(("error", f"Error: {exc}"))

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, text = self.output_queue.get_nowait()
                if kind == "log":
                    self._append_log(text)
                elif kind == "done":
                    self._append_log(f"\n{text}\n")
                    self.status_var.set(text)
                    self._set_running(False)
                    messagebox.showinfo("Listo", text)
                elif kind == "error":
                    self._append_log(f"\n{text}\n")
                    self.status_var.set("Ocurrio un error")
                    self._set_running(False)
                    messagebox.showerror("Error", text)
        except queue.Empty:
            pass
        self.after(150, self._poll_queue)

    def _append_log(self, text: str) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, text)
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _clear_log(self) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _set_running(self, running: bool) -> None:
        if running:
            self.status_var.set("Transcribiendo...")
            self.progress.start(12)
            self.start_button.configure(state=tk.DISABLED)
        else:
            self.progress.stop()
            self.start_button.configure(state=tk.NORMAL)


if __name__ == "__main__":
    TranscriptionApp().mainloop()
