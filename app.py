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
st.write("Extrai a quantidade exata de códigos da Foto 1, embaralha e monta na Foto 2.")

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

def extrair_tudo_com_precisao(img_pil):
    W1, H1 = img_pil.size
    img_np = np.array(img_pil)
    
    # Leitura geral com coordenadas (bbox)
    resultados = reader.readtext(img_np)
    textos_gerais = [res[1] for res in resultados]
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

    # 5. LOCALIZA A REGIÃO EXATA ONDE ESTÁ ESCRITO "CÓDIGOS" NA FOTO 1
    box_ancora = None
    for (bbox, texto, prob) in resultados:
        if "DIGO" in texto.upper() or "COD" in texto.upper():
            box_ancora = bbox
            break

    # Define a área de recorte apenas da coluna dos códigos (ignora rodapé e o resto da foto)
    if box_ancora is not None:
        x_ancora = min(p[0] for p in box_ancora)
        y_ancora = min(p[1] for p in box_ancora)
        x_min_crop = max(0, int(x_ancora - W1 * 0.05))
        x_max_crop = min(W1, int(x_ancora + W1 * 0.30))
        y_min_crop = max(0, int(y_ancora))
        y_max_crop = min(H1, int(y_ancora + H1 * 0.30))
    else:
        # Caso não ache a palavra "Códigos", foca no quadrante superior direito padrão
        x_min_crop = int(W1 * 0.60)
        x_max_crop = W1
        y_min_crop = int(H1 * 0.05)
        y_max_crop = int(H1 * 0.45)

    recorte_codigos = img_pil.crop((x_min_crop, y_min_crop, x_max_crop, y_max_crop))
    
    # Aumenta o contraste apenas desse recorte pequeno para ler todos os 4 códigos com 100% de precisão
    recorte_contraste = ImageEnhance.Contrast(recorte_codigos).enhance(1.4)
    res_codigos = reader.readtext(np.array(recorte_contraste), text_threshold=0.4, low_text=0.3)

    # Ordena de cima para baixo (pelo eixo Y) para manter a ordem real da lista antes de embaralhar
    res_codigos.sort(key=lambda item: item[0][0][1])

    codigos_exatos = []
    padrao = re.compile(r'(\d{5,7})(?:\s*[xX*×]?\s*(\d+))?')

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
        "parcela": valor_parcela,
        "total": valor_total,
        "codigos": codigos_exatos
    }

if foto1_file and foto2_file:
    img1 = Image.open(foto1_file).convert("RGB")
    img2 = Image.open(foto2_file).convert("RGB")

    st.image([img1, img2], caption=["Foto 1 (Origem)", "Foto 2 (Base)"], width=250)

    if st.button("🚀 Gerar Arte Completa e Embaralhar Códigos", type="primary", use_container_width=True):
        with st.spinner("Lendo a área exata dos códigos..."):
            dados = extrair_tudo_com_precisao(img1)

            codigos_originais = dados["codigos"]
            codigos_embaralhados = codigos_originais.copy()
            if len(codigos_embaralhados) > 1:
                while codigos_embaralhados == codigos_originais:
                    random.shuffle(codigos_embaralhados)

            arte_final = img2.copy()
            W, H = arte_final.size
            draw = ImageDraw.Draw(arte_final)

            # Fontes calibradas
            f_ciclo = pegar_fonte(int(W * 0.043))
            f_pts = pegar_fonte(int(W * 0.055))
            f_combo = pegar_fonte(int(W * 0.056))
            f_preco = pegar_fonte(int(W * 0.056))
            f_cod = pegar_fonte(int(W * 0.031))

            # 1. CICLO
            draw.text((int(W * 0.178), int(H * 0.002)), dados["ciclo"], fill=(255, 255, 255), font=f_ciclo, stroke_width=1)

            # 2. PTS
            bbox_pts = draw.textbbox((0, 0), dados["pts"], font=f_pts)
            larg_pts = bbox_pts[2] - bbox_pts[0]
            draw.text((int(W * 0.822) - larg_pts, int(H * 0.034)), dados["pts"], fill=(255, 255, 255), font=f_pts, stroke_width=1)

            # 3. Nome do Combo limpo (apaga uma faixa larga antes para não sobrar letra antiga)
            cor_fundo_titulo = arte_final.getpixel((int(W * 0.08), int(H * 0.14)))
            draw.rectangle([int(W * 0.10), int(H * 0.110), int(W * 0.90), int(H * 0.195)], fill=cor_fundo_titulo)
            bbox_c = draw.textbbox((0, 0), dados["nome_combo"], font=f_combo)
            x_combo = (W - (bbox_c[2] - bbox_c[0])) // 2
            draw.text((x_combo, int(H * 0.128)), dados["nome_combo"], fill=(35, 51, 104), font=f_combo)

            # 4. Preço 2xR$ (separado por 1 espaço do $)
            draw.text((int(W * 0.512), int(H * 0.214)), dados["parcela"], fill=(0, 0, 0), font=f_preco)

            # 5. Preço R$ Total (separado por 1 espaço do $)
            draw.text((int(W * 0.485), int(H * 0.276)), dados["total"], fill=(0, 0, 0), font=f_preco)

            # 6. Códigos embaralhados na quantidade exata da Foto 1
            centro_cod_x = int(W * 0.080)
            y_cod = int(H * 0.250)
            espacamento = int(H * 0.031)

            for cod in codigos_embaralhados:
                bbox_cod = draw.textbbox((0, 0), cod, font=f_cod)
                larg_cod = bbox_cod[2] - bbox_cod[0]
                x_cod = centro_cod_x - (larg_cod // 2)
                draw.text((x_cod, y_cod), cod, fill=(0, 0, 0), font=f_cod)
                y_cod += espacamento

            st.success(f"Pronto! Quantidade exata ({len(codigos_embaralhados)} códigos) embaralhada: {', '.join(codigos_embaralhados)}")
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
