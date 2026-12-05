import streamlit as st
import easyocr
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import random
import re
import io
import os

st.set_page_config(page_title="Embaralhador de Códigos", layout="centered")

st.title("🔀 Embaralhar 4 Códigos e Limpar Base")
st.write("Extrai os 4 códigos da Foto 1, apaga textos e imagens da Foto 2 e cola apenas os códigos embaralhados.")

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
    foto1_file = st.file_uploader("1️⃣ Foto Original (com os 4 códigos)", type=["jpg", "jpeg", "png"])
with col2:
    foto2_file = st.file_uploader("2️⃣ Foto Base (Modelo)", type=["jpg", "jpeg", "png"])

def extrair_todos_codigos(imagem_np):
    # Lê a imagem ampliada e com baixa exigência de contraste para não perder o 4º código
    resultados = reader.readtext(imagem_np, mag_ratio=2.0, text_threshold=0.35, low_text=0.3)
    codigos_extraidos = []
    
    # Captura números de 5 a 7 dígitos, mesmo que o 'x' ou a quantidade estejam colados
    padrao = re.compile(r'(\d{5,7})(?:\s*[xX*×]?\s*(\d+))?')
    
    for (bbox, texto, prob) in resultados:
        if "R$" in texto or "," in texto or "/" in texto or "%" in texto:
            continue
            
        matches = padrao.findall(texto)
        for numero, qtd in matches:
            if qtd and qtd != "1":
                cod_formatado = f"{numero} {qtd}"
            else:
                cod_formatado = numero
                
            if cod_formatado not in codigos_extraidos:
                codigos_extraidos.append(cod_formatado)
                
    return codigos_extraidos

if foto1_file and foto2_file:
    img1 = Image.open(foto1_file).convert("RGB")
    img2 = Image.open(foto2_file).convert("RGB")
    
    st.image([img1, img2], caption=["Foto 1 (Origem)", "Foto 2 (Base)"], width=250)
    
    if st.button("🚀 Limpar Base e Embaralhar os 4 Códigos", type="primary", use_container_width=True):
        with st.spinner("Lendo os 4 códigos e limpando imagens/textos da base..."):
            codigos = extrair_todos_codigos(np.array(img1))
            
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
                
                # Pega a cor exata do fundo claro da base
                cor_fundo = arte_final.getpixel((int(W * 0.15), int(H * 0.14)))
                
                # 1. APAGA TUDO NA FAIXA VERMELHA DO TOPO (CICLO, EDNA ARTES, NATURA, PTS)
                cor_vermelha = arte_final.getpixel((int(W * 0.04), int(H * 0.01)))
                draw.rectangle([int(W * 0.03), int(H * 0.002), int(W * 0.97), int(H * 0.105)], fill=cor_vermelha)
                
                # 2. APAGA O TÍTULO "COMBO" ABAIXO DA FAIXA VERMELHA
                draw.rectangle([int(W * 0.15), int(H * 0.110), int(W * 0.85), int(H * 0.190)], fill=cor_fundo)
                
                # 3. APAGA A IMAGEM DA SACOLINHA NA DIREITA E QUALQUER IMAGEM NA PARTE DE BAIXO
                draw.rectangle([int(W * 0.72), int(H * 0.180), int(W * 0.98), int(H * 0.360)], fill=cor_fundo)
                draw.rectangle([int(W * 0.02), int(H * 0.380), int(W * 0.98), int(H * 0.980)], fill=cor_fundo)
                
                # 4. COLA OS 4 CÓDIGOS EMBARALHADOS CENTRALIZADOS ABAIXO DE "CÓD"
                f_cod = pegar_fonte(int(W * 0.031))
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
                st.image(arte_final, caption="Resultado Final", use_container_width=True)
                
                buf = io.BytesIO()
                arte_final.save(buf, format="JPEG", quality=95)
                st.download_button(
                    label="⬇️ Baixar Imagem Pronta",
                    data=buf.getvalue(),
                    file_name="base_limpa_4_codigos.jpg",
                    mime="image/jpeg",
                    use_container_width=True
                )
