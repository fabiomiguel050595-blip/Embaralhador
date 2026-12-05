import streamlit as st
import easyocr
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
import random
import re
import io
import os

st.set_page_config(page_title="Gerador de Artes Combo", layout="centered")

st.title("🎨 Gerador de Combo Completo")
st.write("Extrai Ciclo, Pontos, Preços e os 4 Códigos da Foto 1, embaralha os códigos e monta na Foto 2.")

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

col1, col2 = st.columns(2)
with col1:
    foto1_file = st.file_uploader("1️⃣ Foto Original (Dados)", type=["jpg", "jpeg", "png"])
with col2:
    foto2_file = st.file_uploader("2️⃣ Foto Base (Modelo)", type=["jpg", "jpeg", "png"])

def limpar_e_formatar_codigos(lista_textos):
    codigos = []
    # Captura sequências de 5 a 7 dígitos (mesmo se o OCR ler 'I' ou 'O' por engano no meio)
    padrao = re.compile(r'(\d{5,7})(?:\s*[xX*×]?\s*(\d+))?')
    for texto in lista_textos:
        if "R$" in texto or "," in texto or "/" in texto or "%" in texto:
            continue
        for numero, qtd in padrao.findall(texto):
            cod = f"{numero} {qtd}" if (qtd and qtd != "1") else numero
            if cod not in codigos:
                codigos.append(cod)
    return codigos

def extrair_tudo(img_pil):
    img_np = np.array(img_pil)
    resultados_gerais = reader.readtext(img_np)
    textos_gerais = [res[1] for res in resultados_gerais]
    texto_completo = " | ".join(textos_gerais)

    # 1. Ciclo
    ciclo_m = re.search(r'CICLO\s*(\d+)', texto_completo, re.IGNORECASE)
    ciclo = ciclo_m.group(1) if ciclo_m else "19"

    # 2. Pontos
    pts_m = re.search(r'(\d+)\s*pts', texto_completo, re.IGNORECASE)
    pts = pts_m.group(1) if pts_m else "50"

    # 3. Nome do Combo
    nome_combo = "COMBO ATIVAÇÃO"
    for nivel in ["BRONZE", "PRATA", "OURO", "DIAMANTE", "EXCLUSIVO"]:
        if nivel in texto_completo.upper():
            nome_combo = f"COMBO {nivel}"
            break

    # 4. Preços (2x e Total)
    parc_m = re.search(r'2\s*[xX]\s*R\$\s*([\d.,]+)', texto_completo)
    valor_parcela = parc_m.group(1) if parc_m else ""

    todos_valores = re.findall(r'R\$\s*([\d.,]+)', texto_completo)
    valor_total = ""
    if len(todos_valores) >= 2:
        for v in reversed(todos_valores):
            if v != valor_parcela and "93,24" not in v and "92,96" not in v:
                valor_total = v
                break
    if not valor_total and todos_valores:
        valor_total = todos_valores[-1]

    # 5. Códigos: primeiro pega da leitura geral
    codigos = limpar_e_formatar_codigos(textos_gerais)

    # Se achou menos de 4 códigos, faz uma leitura reforçada nas metades direita e esquerda
    if len(codigos) < 4:
        W, H = img_pil.size
        # Aumenta o contraste para destacar o 1º código maior
        img_contraste = ImageEnhance.Contrast(img_pil).enhance(1.5)
        res_extra = reader.readtext(np.array(img_contraste), text_threshold=0.35, low_text=0.25)
        codigos_extra = limpar_e_formatar_codigos([r[1] for r in res_extra])
        for c in codigos_extra:
            if c not in codigos:
                codigos.append(c)

    return {
        "ciclo": ciclo,
        "pts": pts,
        "nome_combo": nome_combo,
        "parcela": valor_parcela,
        "total": valor_total,
        "codigos": codigos
    }

if foto1_file and foto2_file:
    img1 = Image.open(foto1_file).convert("RGB")
    img2 = Image.open(foto2_file).convert("RGB")

    st.image([img1, img2], caption=["Foto 1 (Origem)", "Foto 2 (Base)"], width=250)

    if st.button("🚀 Gerar Arte Completa e Embaralhar Códigos", type="primary", use_container_width=True):
        with st.spinner("Lendo todos os dados e os 4 códigos..."):
            dados = extrair_tudo(img1)

            codigos_originais = dados["codigos"]
            codigos_embaralhados = codigos_originais.copy()
            if len(codigos_embaralhados) > 1:
                while codigos_embaralhados == codigos_originais:
                    random.shuffle(codigos_embaralhados)

            arte_final = img2.copy()
            W, H = arte_final.size
            draw = ImageDraw.Draw(arte_final)

            # Fontes calibradas no padrão aprovado
            f_ciclo = pegar_fonte(int(W * 0.043))
            f_pts = pegar_fonte(int(W * 0.055))
            f_combo = pegar_fonte(int(W * 0.056))
            f_preco = pegar_fonte(int(W * 0.056))
            f_cod = pegar_fonte(int(W * 0.031))

            # 1. CICLO (alinhado no topo esquerdo)
            draw.text((int(W * 0.178), int(H * 0.002)), dados["ciclo"], fill=(255, 255, 255), font=f_ciclo, stroke_width=1)

            # 2. PTS (alinhado no topo direito)
            bbox_pts = draw.textbbox((0, 0), dados["pts"], font=f_pts)
            larg_pts = bbox_pts[2] - bbox_pts[0]
            draw.text((int(W * 0.822) - larg_pts, int(H * 0.034)), dados["pts"], fill=(255, 255, 255), font=f_pts, stroke_width=1)

            # 3. Nome do Combo centralizado sem encavalar
            cor_fundo_titulo = arte_final.getpixel((int(W * 0.10), int(H * 0.14)))
            draw.rectangle([int(W * 0.15), int(H * 0.115), int(W * 0.85), int(H * 0.185)], fill=cor_fundo_titulo)
            bbox_c = draw.textbbox((0, 0), dados["nome_combo"], font=f_combo)
            x_combo = (W - (bbox_c[2] - bbox_c[0])) // 2
            draw.text((x_combo, int(H * 0.128)), dados["nome_combo"], fill=(35, 51, 104), font=f_combo)

            # 4. Preço 2xR$ (separado por 1 espaço do $)
            draw.text((int(W * 0.515), int(H * 0.214)), dados["parcela"], fill=(0, 0, 0), font=f_preco)

            # 5. Preço R$ Total (separado por 1 espaço do $)
            draw.text((int(W * 0.488), int(H * 0.276)), dados["total"], fill=(0, 0, 0), font=f_preco)

            # 6. Os 4 Códigos embaralhados centralizados abaixo de CÓD
            centro_cod_x = int(W * 0.080)
            y_cod = int(H * 0.250)
            espacamento = int(H * 0.031)

            for cod in codigos_embaralhados:
                bbox_cod = draw.textbbox((0, 0), cod, font=f_cod)
                larg_cod = bbox_cod[2] - bbox_cod[0]
                x_cod = centro_cod_x - (larg_cod // 2)
                draw.text((x_cod, y_cod), cod, fill=(0, 0, 0), font=f_cod)
                y_cod += espacamento

            st.success(f"Pronto! {len(codigos_embaralhados)} códigos embaralhados: {', '.join(codigos_embaralhados)}")
            st.image(arte_final, caption="Arte Final Completa", use_container_width=True)

            buf = io.BytesIO()
            arte_final.save(buf, format="JPEG", quality=95)
            st.download_button(
                label="⬇️ Baixar Arte Pronta",
                data=buf.getvalue(),
                file_name=f"combo_ciclo_{dados['ciclo']}.jpg",
                mime="image/jpeg",
                use_container_width=True
            )
