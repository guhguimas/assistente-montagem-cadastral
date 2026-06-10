import pandas as pd
import re


class ETLRobot:

    def __init__(self, config):
        self.config = config
        self.stop_requested = False

    # =========================
    # CANCELAMENTO
    # =========================
    def set_cancel_flag(self, flag):
        self.stop_requested = flag

    def check_stop(self):
        if self.stop_requested:
            raise Exception("Execução cancelada pelo usuário")
    
    def apply_text_rules(self, df):

        sistema = self.config.get("sistema", {})

        # =====================
        # ARRUMAR
        # =====================

        for col in sistema.get("trim_fields", []):

            if col not in df.columns:
                continue

            df[col] = df[col].apply(self.clean_text)

        # =====================
        # MAIÚSCULA
        # =====================

        for col in sistema.get("uppercase_fields", []):

            if col not in df.columns:
                continue

            df[col] = (
                df[col]
                .fillna("")
                .astype(str)
                .str.upper()
            )
    
        # =====================
        # REGEX REPLACE
        # =====================

        for coluna, replaces in sistema.get("replace_fields", {}).items():

            if coluna not in df.columns:
                continue

            df[coluna] = df[coluna].fillna("").astype(str)

            for padrao, substituto in replaces.items():

                df[coluna] = df[coluna].str.replace(
                    padrao,
                    substituto,
                    regex=True
                )

        return df

    def clean_text(self, value):

        if pd.isna(value):
            return ""

        value = str(value)

        # remove espaços duplicados
        value = re.sub(r"\s+", " ", value)

        # remove espaços início/fim
        return value.strip()

    # =========================
    # LOAD
    # =========================
    def load_data(self):

        self.check_stop()

        self.df_contracts = pd.read_excel(
            self.config["inputs"]["contracts_file"]
        )

        self.df_base = pd.read_excel(
            self.config["inputs"]["base_file"]
        )

    # =========================
    # FILTER
    # =========================
    def filter_base(self):
        
        self.check_stop()

        contracts_col = self.config["keys"]["contracts_column"]
        base_col = self.config["keys"]["base_column"]

        contratos = self.df_contracts[contracts_col].astype(str).unique()

        self.df_base = self.df_base[
            self.df_base[base_col].astype(str).isin(contratos)
        ]

    # =========================
    # COMPUTED FIELDS
    # =========================
    def apply_computed_fields(self):

        self.check_stop()

        computed = self.config.get("computed_fields", {})

        for col, rule in computed.items():

            self.check_stop()

            if rule["type"] == "concat":

                self.df_base[col] = (
                    self.df_base[rule["fields"][0]].fillna("").astype(str)
                    + self.df_base[rule["fields"][1]].fillna("").astype(str)
                )

            elif rule["type"] == "concat_fallback":

                primary = (
                    self.df_base[rule["primary"][0]].fillna("").astype(str)
                    + self.df_base[rule["primary"][1]].fillna("").astype(str)
                )

                fallback = (
                    self.df_base[rule["fallback"][0]].fillna("").astype(str)
                    + self.df_base[rule["fallback"][1]].fillna("").astype(str)
                )

                self.df_base[col] = primary.where(
                    primary.notnull() & (primary != ""),
                    fallback
                )
            
            elif rule["type"] == "fallback":

                primary_col = rule["primary"][0]
                fallback_col = rule["fallback"][0]

                self.df_base[col] = self.df_base[primary_col]

                self.df_base[col] = self.df_base[col].fillna("")

                self.df_base[col] = self.df_base[col].replace("", pd.NA)

                self.df_base[col] = self.df_base[col].fillna(
                    self.df_base[fallback_col]
                )

    def format_date_column(self, column_name):

        if column_name not in self.df_base.columns:
            return

        coluna = self.df_base[column_name]

        # Se já for datetime
        if pd.api.types.is_datetime64_any_dtype(coluna):

            self.df_base[column_name] = (
                coluna.dt.strftime("%d/%m/%Y")
            )

            return

        # Se for numérica (serial excel)
        if pd.api.types.is_numeric_dtype(coluna):

            self.df_base[column_name] = pd.to_datetime(
                coluna,
                unit="D",
                origin="1899-12-30",
                errors="coerce"
            ).dt.strftime("%d/%m/%Y")

            return

        # Se for texto
        self.df_base[column_name] = pd.to_datetime(
            coluna,
            errors="coerce",
            dayfirst=True
        ).dt.strftime("%d/%m/%Y")

    def clean_numeric_columns(self, df):

        numeric_fields = self.config["sistema"].get(
            "numeric_as_text_fields",
            []
        )

        for col in numeric_fields:

            if col not in df.columns:
                continue

            df[col] = (
                df[col]
                .fillna("")
                .astype(str)
                .str.replace(".0", "", regex=False)
            )

        return df
    
    # =========================
    # BUILD OUTPUT
    # =========================
    def build_output(self):

        self.check_stop()

        mapping = self.config["mapping"]

        df_final = pd.DataFrame()

        # =========================
        # FIX DATA FORMAT ANTES DO MAP
        # =========================
        self.format_date_column(
            "Data de Nascimento/Data de Fundação"
        )

        # =========================
        # MAPPING
        # =========================
        for target_col, source_col in mapping.items():

            self.check_stop()

            if source_col in self.df_base.columns:
                df_final[target_col] = self.df_base[source_col]
            else:
                df_final[target_col] = ""

        # =========================
        # COMPUTED FIELDS
        # =========================
        for col in self.config.get("computed_fields", {}):

            if col in self.df_base.columns:
                df_final[col] = self.df_base[col]

        # =========================
        # CONSTANTS (AGORA FUNCIONA)
        # =========================
        constants = self.config.get("constants", {})

        for col, value in constants.items():
            df_final[col] = value

        # =========================
        # LAYOUT FINAL
        # =========================

        for campo in self.config["sistema"].get("date_fields", []):
            self.format_date_column(campo)

        layout = self.config["layout"]

        for coluna in layout:

            if coluna not in df_final.columns:
                df_final[coluna] = ""

        df_final = df_final.reindex(columns=layout)

        df_final = self.clean_numeric_columns(df_final)

        df_final = self.apply_text_rules(df_final)

        self.df_final = df_final

    # =========================
    # EXPORT
    # =========================
    def export(self):

        self.check_stop()

        out = self.config["output"]

        self.df_final.to_csv(
            out["file"],
            index=False,
            sep=out["delimiter"],
            encoding=out["encoding"]
        )

    # =========================
    # RUN
    # =========================
    def run(self):
        self.load_data()
        self.filter_base()
        self.apply_computed_fields()
        self.build_output()
        self.export()