import streamlit as st
import easyocr
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from rembg import remove
import random
import re
import io
import os

st.set_page_config(page_title="Gerador de Artes Pro", layout="centered")

st.title("🎨 Gerador de Artes & Catálogos Pro")
st.write("Extrai dados, recorta os produtos sem fundo, embaralha os códigos e monta no seu modelo.")

@st.cache_resource
def carregar_ocr():
    return easyocr.Reader(['pt'], gpu=False)

reader = carregar_ocr()

def pegar_fonte(tamanho):
    caminhos = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
    ]
    for c in caminhos:
        if os.path.exists(c):
            return ImageFont.truetype(c, tamanho)
    return ImageFont.load_default()

# Seletor de Modo / Marca (Ponto 3: Suporte a outros catálogos)
modo_marca = st.selectbox(
    "Escolha o modelo de catálogo:",
    ["Natura (Padrão Base Vermelha/Amarela)", "Genérico / Outras Marcas (Modo Flexível)"]
)

col1, col2 = st.columns(2)
with col1:
    foto1_file = st.file_uploader("1️⃣ Foto Original (Dados + Produtos)", type=["jpg", "jpeg", "png"])
with col2:
    foto2_file = st.file_uploader("2️⃣ Foto Base (Seu Modelo)", type=["jpg", "jpeg", "png"])

col_op1, col_op2 = st.columns(2)
with col_op1:
    incluir_produtos = st.checkbox("🧴 Recortar e colar produtos no centro", value=True)
with col_op2:
    embaralhar_cods = st.checkbox("🔀 Embaralhar ordem dos códigos", value=True)

def extrair_dados_completos(img_pil):
    W1, H1 = img_pil.size
    img_np = np.array(img_pil)
    
    resultados = reader.readtext(img_np)
    textos_gerais = [res[1] for res in resultados]
    texto_completo = " | ".join(textos_gerais)

    # 1. Ciclo
    ciclo_m = re.search(r'CICLO\s*(\d+)', texto_completo, re.IGNORECASE)
    ciclo = ciclo_m.group(1) if ciclo_m else ""

    # 2. Pontos
    pts_m = re.search(r'(\d+)\s*pts', texto_completo, re.IGNORECASE)
    pts = pts_m.group(1) if pts_m else ""

    # 3. Nome do Combo
    nome_combo = "COMBO ATIVAÇÃO"
    for nivel in ["BRONZE", "PRATA", "OURO", "DIAMANTE", "EXCLUSIVO", "PRESENTE"]:
        if nivel in texto_completo.upper():
            nome_combo = f"COMBO {nivel}"
            break

    # 4. Preços (Parcelado e Total)
    parc_m = re.search(r'(\d+\s*[xX])\s*R\$\s*([\d.,]+)', texto_completo)
    qtd_parcelas = parc_m.group(1).lower() if parc_m else "2x"
    valor_parcela = parc_m.group(2) if parc_m else ""

    todos_valores = re.findall(r'R\$\s*([\d.,]+)', texto_completo)
    valor_total = ""
    if len(todos_valores) >= 2:
        for v in reversed(todos_valores):
            if v != valor_parcela and "93,24" not in v and "92,96" not in v:
                valor_total = v
                break
    if not valor_total and todos_valores:
        valor_total = todos_valores[-1]

    # 5. Localiza a coluna exata dos códigos na Foto 1
    box_ancora = None
    for (bbox, texto, prob) in resultados:
        if "DIGO" in texto.upper() or "COD" in texto.upper():
            box_ancora = bbox
            break

    if box_ancora is not None:
        x_ancora = min(p[0] for p in box_ancora)
        y_ancora = min(p[1] for p in box_ancora)
        x_min_crop = max(0, int(x_ancora - W1 * 0.05))
        x_max_crop = min(W1, int(x_ancora + W1 * 0.32))
        y_min_crop = max(0, int(y_ancora))
        y_max_crop = min(H1, int(y_ancora + H1 * 0.35))
    else:
        x_min_crop = int(W1 * 0.55)
        x_max_crop = W1
        y_min_crop = int(H1 * 0.05)
        y_max_crop = int(H1 * 0.50)

    recorte_codigos = img_pil.crop((x_min_crop, y_min_crop, x_max_crop, y_max_crop))
    recorte_contraste = ImageEnhance.Contrast(recorte_codigos).enhance(1.4)
    res_codigos = reader.readtext(np.array(recorte_contraste), text_threshold=0.4, low_text=0.3)
    res_codigos.sort(key=lambda item: item[0][0][1])

    codigos_exatos = []
    padrao = re.compile(r'(\d{4,7})(?:\s*[xX*×]?\s*(\d+))?')

    for (bbox, texto, prob) in res_codigos:
        if "R$" in texto or "," in texto or "/" in texto or "%" in texto:
            continue
        for numero, qtd in padrao.findall(texto):
            cod = f"{numero} {qtd}" if (qtd and qtd != "1") else numero
            if cod not in codigos_exatos:
                codigos_exatos.append(cod)

    return {
        "ciclo": ciclo,
        "pts": pts,
        "nome_combo": nome_combo,
        "qtd_parcelas": qtd_parcelas,
        "parcela": valor_parcela,
        "total": valor_total,
        "codigos": codigos_exatos
    }

def extrair_produtos_sem_fundo(img_pil):
    W1, H1 = img_pil.size
    # Recorta a metade inferior da Foto 1 onde ficam os frascos/produtos
    area_produtos = img_pil.crop((int(W1 * 0.05), int(H1 * 0.42), int(W1 * 0.95), int(H1 * 0.94)))
    sem_fundo = remove(area_produtos)
    
    # Corta as bordas transparentes sobrando ao redor dos frascos
    bbox = sem_fundo.getbbox()
    if bbox:
        sem_fundo = sem_fundo.crop(bbox)
    return sem_fundo

if foto1_file and foto2_file:
    img1 = Image.open(foto1_file).convert("RGB")
    img2 = Image.open(foto2_file).convert("RGB")

    st.image([img1, img2], caption=["Foto 1 (Origem)", "Foto 2 (Base)"], width=250)

    if st.button("🚀 Gerar Arte Final Completa", type="primary", use_container_width=True):
        with st.spinner("Processando textos, recortando produtos e montando a arte..."):
            dados = extrair_dados_completos(img1)

            # Permite conferência/edição rápida caso o usuário queira ajustar algo antes ou depois
            codigos_lista = dados["codigos"].copy()
            if embaralhar_cods and len(codigos_lista) > 1:
                orig = codigos_lista.copy()
                while codigos_lista == orig:
                    random.shuffle(codigos_lista)

            arte_final = img2.copy().convert("RGBA")
            W, H = arte_final.size
            draw = ImageDraw.Draw(arte_final)

            # Fontes calibradas pela altura H (Ponto 1: Alinhamento e tamanho exatos)
            f_ciclo = pegar_fonte(int(H * 0.032))
            f_pts = pegar_fonte(int(H * 0.042))
            f_combo = pegar_fonte(int(H * 0.038))
            f_preco = pegar_fonte(int(H * 0.056))
            f_cod = pegar_fonte(int(H * 0.022))

            if modo_marca == "Natura (Padrão Base Vermelha/Amarela)":
                # 1. CICLO
                if dados["ciclo"]:
                    draw.text((int(W * 0.192), int(H * 0.008)), dados["ciclo"], fill=(255, 255, 255, 255), font=f_ciclo, stroke_width=1)

                # 2. PTS
                if dados["pts"]:
                    bbox_pts = draw.textbbox((0, 0), dados["pts"], font=f_pts)
                    larg_pts = bbox_pts[2] - bbox_pts[0]
                    draw.text((int(W * 0.808) - larg_pts, int(H * 0.042)), dados["pts"], fill=(255, 255, 255, 255), font=f_pts, stroke_width=1)

                # 3. Limpa o título antigo por completo e escreve o Nome do Combo
                draw.rectangle([int(W * 0.05), int(H * 0.110), int(W * 0.95), int(H * 0.195)], fill=(255, 255, 255, 255))
                bbox_c = draw.textbbox((0, 0), dados["nome_combo"], font=f_combo)
                x_combo = (W - (bbox_c[2] - bbox_c[0])) // 2
                draw.text((x_combo, int(H * 0.128)), dados["nome_combo"], fill=(35, 51, 104, 255), font=f_combo, stroke_width=1)

                # 4. Preços alinhados e no mesmo tamanho do R$
                if dados["parcela"]:
                    draw.text((int(W * 0.525), int(H * 0.205)), dados["parcela"], fill=(0, 0, 0, 255), font=f_preco, stroke_width=1)
                if dados["total"]:
                    draw.text((int(W * 0.495), int(H * 0.268)), dados["total"], fill=(0, 0, 0, 255), font=f_preco, stroke_width=1)

                # 5. Códigos embaralhados abaixo de CÓD
                centro_cod_x = int(W * 0.080)
                y_cod = int(H * 0.250)
                espacamento = int(H * 0.031)

                for cod in codigos_lista:
                    bbox_cod = draw.textbbox((0, 0), cod, font=f_cod)
                    larg_cod = bbox_cod[2] - bbox_cod[0]
                    x_cod = centro_cod_x - (larg_cod // 2)
                    draw.text((x_cod, y_cod), cod, fill=(0, 0, 0, 255), font=f_cod)
                    y_cod += espacamento

                # 6. Ponto 2: Recorta os produtos sem fundo e cola centralizado na parte branca inferior
                if incluir_produtos:
                    produtos_png = extrair_produtos_sem_fundo(img1)
                    max_w = int(W * 0.72)
                    max_h = int(H * 0.48)
                    produtos_png.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
                    
                    pos_x = (W - produtos_png.width) // 2
                    pos_y = int(H * 0.39) + ((max_h - produtos_png.height) // 2)
                    arte_final.paste(produtos_png, (pos_x, pos_y), produtos_png)

            else:
                # Modo Flexível para Outras Marcas: coloca produtos no centro e bloco de códigos/preços organizado
                if incluir_produtos:
                    produtos_png = extrair_produtos_sem_fundo(img1)
                    produtos_png.thumbnail((int(W * 0.75), int(H * 0.50)), Image.Resampling.LANCZOS)
                    arte_final.paste(produtos_png, ((W - produtos_png.width) // 2, int(H * 0.35)), produtos_png)
                
                y_texto = int(H * 0.20)
                for cod in codigos_lista:
                    draw.text((int(W * 0.08), y_texto), f"Cód: {cod}", fill=(0, 0, 0, 255), font=f_cod)
                    y_texto += int(H * 0.03)
                if dados["total"]:
                    draw.text((int(W * 0.45), int(H * 0.22)), f"R$ {dados['total']}", fill=(0, 0, 0, 255), font=f_preco)

            arte_rgb = arte_final.convert("RGB")
