import streamlit as st
import easyocr
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import random
import re
import io
import os

st.set_page_config(page_title="Embaralhador de Códigos", layout="centered")

st.title("🔀 Embaralhar Códigos na Base")
st.write("Envie a foto original para extrair os códigos e a sua foto base para colar apenas os códigos embaralhados.")

@st.cache_resource
def carregar_ocr():
    return easyocr.Reader(['pt'], gpu=False)

reader = carregar_ocr()

def pegar_fonte(tamanho):
    caminhos_possiveis = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
    ]
    for caminho in caminhos_possiveis:
        if os.path.exists(caminho):
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default(size=tamanho)

col1, col2 = st.columns(2)
with col1:
    foto1_file = st.file_uploader("1️⃣ Foto Original (com os códigos)", type=["jpg", "jpeg", "png"])
with col2:
    foto2_file = st.file_uploader("2️⃣ Foto Base (Modelo)", type=["jpg", "jpeg", "png"])

def formatar_codigo(texto_bruto):
    match = re.search(r'(\d{4,7})\s*[xX*]\s*(\d+)', texto_bruto)
    if match:
        numero = match.group(1)
        qtd = match.group(2)
        if qtd == "1":
            return numero
        else:
            return f"{numero} {qtd}"
    return texto_bruto.strip()

def extrair_codigos(imagem_np):
    resultados = reader.readtext(imagem_np)
    textos = [res[1] for res in resultados]
    padrao_codigo = re.compile(r'\d{4,7}\s*[xX*]\s*\d+')
    return [formatar_codigo(t) for t in textos if padrao_codigo.search(t)]

if foto1_file and foto2_file:
    img1 = Image.open(foto1_file).convert("RGB")
    img2 = Image.open(foto2_file).convert("RGB")
    
    st.image([img1, img2], caption=["Foto 1 (Origem)", "Foto 2 (Base)"], width=250)
    
    if st.button("🎲 Embaralhar Apenas os Códigos", type="primary", use_container_width=True):
        with st.spinner("Lendo e embaralhando os códigos..."):
            codigos = extrair_codigos(np.array(img1))
            
            if not codigos:
                st.error("Não encontrei códigos na primeira imagem.")
            else:
                codigos_embaralhados = codigos.copy()
                if len(codigos_embaralhados) > 1:
                    while codigos_embaralhados == codigos:
                        random.shuffle(codigos_embaralhados)
                
                arte_final = img2.copy()
                W, H = arte_final.size
                draw = ImageDraw.Draw(arte_final)
                
                f_cod = pegar_fonte(int(W * 0.032))
                
                # Cola apenas os códigos embaralhados centralizados abaixo de "CÓD"
                centro_cod_x = int(W * 0.080)
                y_cod = int(H * 0.252)
                espacamento = int(H * 0.034)
                
                for cod in codigos_embaralhados:
                    bbox_cod = draw.textbbox((0, 0), cod, font=f_cod)
                    larg_cod = bbox_cod[2] - bbox_cod[0]
                    x_cod = centro_cod_x - (larg_cod // 2)
                    draw.text((x_cod, y_cod), cod, fill=(0, 0, 0), font=f_cod)
                    y_cod += espacamento
                    
                st.success("Pronto! Apenas os códigos foram embaralhados e inseridos.")
                st.image(arte_final, caption="Resultado Final", use_container_width=True)
                
                buf = io.BytesIO()
                arte_final.save(buf, format="JPEG", quality=95)
                st.download_button(
                    label="⬇️ Baixar Imagem Pronta",
                    data=buf.getvalue(),
                    file_name="codigos_embaralhados.jpg",
                    mime="image/jpeg",
                    use_container_width=True
                )
