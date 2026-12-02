import os
import re
import pandas as pd
import streamlit as st
from supabase import Client, create_client


@st.cache_resource
def obter_supabase() -> Client:
    url = st.secrets["supabase_url"]
    key = st.secrets["supabase_key"]
    return create_client(url, key)


def texto_seguro(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float) and pd.isna(valor):
        return ""
    return str(valor).strip()


def apenas_digitos(valor) -> str:
    return re.sub(r"\D", "", texto_seguro(valor))


def formatar_moeda_br(valor) -> str:
    try:
        v = float(valor or 0.0)
    except (TypeError, ValueError):
        v = 0.0
    formatado = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatado}"


def formatar_telefone(num) -> str:
    dig = apenas_digitos(num)
    if len(dig) == 11:
        return f"({dig[:2]}) {dig[2:7]}-{dig[7:]}"
    if len(dig) == 10:
        return f"({dig[:2]}) {dig[2:6]}-{dig[6:]}"
    return texto_seguro(num)


def formatar_documento(valor) -> str:
    dig = apenas_digitos(valor)
    if len(dig) == 11:
        return f"{dig[:3]}.{dig[3:6]}.{dig[6:9]}-{dig[9:]}"
    if len(dig) == 14:
        return f"{dig[:2]}.{dig[2:5]}.{dig[5:8]}/{dig[8:12]}-{dig[12:]}"
    return texto_seguro(valor)


def localizar_logo(arquivo_referencia: str | None = None):
    base_dir = os.path.dirname(os.path.abspath(arquivo_referencia or __file__))
    raiz_dir = os.path.dirname(base_dir) if os.path.basename(base_dir) == "paginas" else base_dir
    pastas_busca = [base_dir, raiz_dir, os.path.join(raiz_dir, "paginas"), os.getcwd()]
    extensoes_validas = (".png", ".jpg", ".jpeg")

    for pasta in pastas_busca:
        if not pasta or not os.path.isdir(pasta):
            continue
        for nome_exato in ["logo.png", "logo.jpg", "logo.jpeg"]:
            caminho = os.path.join(pasta, nome_exato)
            if os.path.isfile(caminho):
                return caminho
        try:
            for arq in sorted(os.listdir(pasta)):
                nome_low = arq.lower()
                if nome_low.startswith("logo") and nome_low.endswith(extensoes_validas):
                    caminho = os.path.join(pasta, arq)
                    if os.path.isfile(caminho):
                        return caminho
        except OSError:
            continue

    return None


def localizar_fontes_ttf():
    conjuntos = [
        {
            "regular": r"C:\Windows\Fonts\arial.ttf",
            "bold": r"C:\Windows\Fonts\arialbd.ttf",
            "italic": r"C:\Windows\Fonts\ariali.ttf",
        },
        {
            "regular": r"C:\Windows\Fonts\DejaVuSans.ttf",
            "bold": r"C:\Windows\Fonts\DejaVuSans-Bold.ttf",
            "italic": r"C:\Windows\Fonts\DejaVuSans-Oblique.ttf",
        },
        {
            "regular": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "bold": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "italic": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
        },
        {
            "regular": "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "bold": "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "italic": "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf",
        },
    ]
    for conj in conjuntos:
        if os.path.isfile(conj["regular"]):
            return {
                "regular": conj["regular"],
                "bold": conj["bold"] if os.path.isfile(conj["bold"]) else conj["regular"],
                "italic": conj["italic"] if os.path.isfile(conj["italic"]) else conj["regular"],
            }
    return None