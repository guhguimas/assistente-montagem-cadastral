import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import ttk
import threading
import json

from engine import ETLRobot


class App:

    def __init__(self, root):
        self.running = False
        self.stop_requested = False

        self.root = root
        self.root.title("Robô de Dados Cadastrais")
        self.root.geometry("900x700")

        self.contracts_file = ""
        self.base_file = ""
        self.output_folder = ""
        self.output_name = "resultado.csv"

        self.build_ui()


    # =========================
    # UI
    # =========================
    def build_ui(self):
        
        titulo = tk.Label(self.root, text="Assistente de Montagem Cadastral", font=("Segoe UI", 14, "bold"))
        titulo.pack(pady=(10, 0))

        subtitulo = tk.Label(self.root, text="Geração automática do layout para conferência e complementação.", font=("Segoe UI", 9))
        subtitulo.pack(pady=(0, 10))

        observacao = tk.Label(self.root, text="Selecione os arquivos e execute o processamento.", font=("Segoe UI", 9))
        observacao.pack(anchor="w", padx=10)

        frame_contratos = ttk.LabelFrame(self.root)
        frame_contratos.pack(fill="x", padx=10, pady=5)
        tk.Label(frame_contratos, text="Arquivo Contratos", width=15, anchor="w").pack(side="left")
        self.contracts_entry = tk.Entry(frame_contratos)
        self.contracts_entry.pack(side="left", fill="x", expand=True, padx=5)
        tk.Button(frame_contratos, text="...", width=5, command=self.select_contracts).pack(side="right")
        
        
        frame_base = ttk.LabelFrame(self.root)
        frame_base.pack(fill="x", padx=10, pady=5)
        tk.Label(frame_base, text="Base de Dados", width=15, anchor="w").pack(side="left")
        self.base_entry = tk.Entry(frame_base)
        self.base_entry.pack(side="left", fill="x", expand=True, padx=5)
        tk.Button(frame_base, text="...", width=5, command=self.select_base).pack(side="right")


        frame_output = ttk.LabelFrame(self.root)
        frame_output.pack(fill="x", padx=10, pady=5)
        tk.Label(frame_output, text="Pasta de Saída", width=15, anchor="w").pack(side="left")
        self.output_folder_entry = tk.Entry(frame_output)
        self.output_folder_entry.pack(side="left", fill="x", expand=True, padx=5)
        tk.Button(frame_output, text="...", width=5, command=self.select_output_folder).pack(side="right")
        
        
        tk.Label(self.root, text="Nome do Arquivo:").pack()
        self.output_entry = tk.Entry(self.root)
        self.output_entry.insert(0, "CONTRATOS DADOS CADASTRAIS.csv")
        self.output_entry.pack(fill="x", padx=5)

        frame_buttons = ttk.LabelFrame(self.root)
        frame_buttons.pack(pady=10)

        tk.Button(frame_buttons, text="EXECUTAR ROBÔ", width=20, bg="green", fg="white", command=self.run_robot).pack(side="left", padx=5)
        tk.Button(frame_buttons, text="CANCELAR", width=20, bg="red", fg="white", command=self.cancel_robot).pack(side="left", padx=5)

        self.progress = ttk.Progressbar(self.root, orient="horizontal", length=500, mode="indeterminate")
        self.progress.pack(pady=10)

        self.log_box = tk.Text(self.root, height=15)
        self.log_box.pack(fill="both", expand=True)


    # =========================
    # FILE SELECTORS
    # =========================
    def select_contracts(self):
        self.contracts_file = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx")])
        self.contracts_entry.delete(0, tk.END)
        self.contracts_entry.insert(0, self.contracts_file)
        self.log(f"Contratos: {self.contracts_file}")

    def select_base(self):
        self.base_file = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx")])
        self.base_entry.delete(0, tk.END)
        self.base_entry.insert(0, self.base_file)
        self.log(f"Base de Dados: {self.base_file}")

    def select_output_folder(self):
        self.output_folder = filedialog.askdirectory()
        self.output_folder_entry.delete(0, tk.END)
        self.output_folder_entry.insert(0, self.output_folder)
        self.log(f"Pasta saída: {self.output_folder}")


    # =========================
    # LOG
    # =========================
    def log(self, msg):
        self.log_box.insert(tk.END, msg + "\n")
        self.log_box.see(tk.END)
        self.root.update_idletasks()
    
    def load_json(self, path):

        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # =========================
    # RUN ROBOT
    # =========================
    def run_robot(self):

        if self.running:
            return

        self.running = True
        self.stop_requested = False

        self.progress.start(10)
        self.log("[1/5] Iniciando robô...")

        threading.Thread(target=self.process, daemon=True).start()


    # =========================
    # PROCESS
    # =========================
    def process(self):

        try:
            # check cancel
            if self.stop_requested:
                raise Exception("Execução cancelada pelo usuário")

            config = {
                "inputs": self.load_json("config/inputs.json"),
                "output": self.load_json("config/output.json"),
                "mapping": self.load_json("config/mapping.json"),
                "constants": self.load_json("config/constants.json"),
                "computed_fields": self.load_json("config/computed_fields.json"),
                "layout": self.load_json("config/layout.json"),
                "keys": self.load_json("config/keys.json"),
                "sistema": self.load_json("config/sistema.json"),
                "filter": self.load_json("config/filter.json")
            }

            config["inputs"]["contracts_file"] = self.contracts_file
            config["inputs"]["base_file"] = self.base_file

            output_name = self.output_entry.get()
            config["output"]["file"] = f"{self.output_folder}/{output_name}"

            self.root.after(0, lambda: self.log("[2/5] Config carregada"))

            robot = ETLRobot(config)

            # 🔥 IMPORTANTE: sincroniza flag de cancelamento
            robot.stop_requested = self.stop_requested

            self.root.after(0, lambda: self.log("[3/5] Processando dados..."))

            robot.load_data()
            robot.filter_base()

            self.root.after(0, lambda: self.log("[4/5] Aplicando regras..."))

            robot.apply_computed_fields()
            robot.build_output()

            self.root.after(0, lambda: self.log("[5/5] Exportando arquivo..."))

            robot.export()

            self.root.after(0, self.finish_success)

        except Exception as e:
            self.root.after(0, self.finish_error, str(e))


    # =========================
    # FINALIZAÇÃO
    # =========================
    def finish_success(self):

        self.running = False
        self.progress.stop()
        self.progress["value"] = 100

        self.log("✅ Processo finalizado com sucesso!")

        messagebox.showinfo("Sucesso", "Arquivo gerado com sucesso!")


    def finish_error(self, error):

        self.running = False
        self.progress.stop()

        self.log(f"❌ Erro: {error}")

        messagebox.showerror("Erro", str(error))


    # =========================
    # CANCELAMENTO
    # =========================
    def cancel_robot(self):

        if not self.running:
            return

        self.stop_requested = True
        self.log("⚠️ Cancelamento solicitado...")


# =========================
# START APP
# =========================
if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()