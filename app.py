import streamlit as st
import easyocr
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import random
import re
import io
import urllib.request
import os

st.set_page_config(page_title="Gerador de Artes Combo", layout="centered")

st.title("🎨 Gerador de Combo Automático")
st.write("Envie a foto original com os dados e a sua foto modelo (template) para preencher e embaralhar os códigos.")

# Baixa uma fonte negrito geométrica (Montserrat Bold) para ficar igual à da Foto 2
@st.cache_resource
def carregar_fontes():
    font_path = "Montserrat-Bold.ttf"
    if not os.path.exists(font_path):
        url = "https://github.com"
        try:
            urllib.request.urlretrieve(url, font_path)
        except:
            font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    return font_path

@st.cache_resource
def carregar_ocr():
    return easyocr.Reader(['pt'], gpu=False)

reader = carregar_ocr()
caminho_fonte = carregar_fontes()

def pegar_fonte(tamanho):
    try:
        return ImageFont.truetype(caminho_fonte, tamanho)
    except:
        return ImageFont.load_default()

# Campos de upload para as 2 fotos
col1, col2 = st.columns(2)
with col1:
    foto1_file = st.file_uploader("1️⃣ Foto com os dados (Original)", type=["jpg", "jpeg", "png"])
with col2:
    foto2_file = st.file_uploader("2️⃣ Foto modelo (Seu Template)", type=["jpg", "jpeg", "png"])

def extrair_dados(imagem_np):
    resultados = reader.readtext(imagem_np)
    textos = [res[1] for res in resultados]
    texto_completo = " | ".join(textos)
    
    # 1. Ciclo
    ciclo_match = re.search(r'CICLO\s*(\d+)', texto_completo, re.IGNORECASE)
    ciclo = ciclo_match.group(1) if ciclo_match else "19"
    
    # 2. Pontos
    pts_match = re.search(r'(\d+)\s*pts', texto_completo, re.IGNORECASE)
    pts = pts_match.group(1) if pts_match else "50"
    
    # 3. Nome do combo (procura palavras em caixa alta logo após 'combo' ou 'natura')
    nome_combo = "COMBO ATIVAÇÃO"
    for i, t in enumerate(textos):
        if "combo" in t.lower() and i + 1 < len(textos):
            candidato = textos[i + 1].strip()
            if not any(char.isdigit() for char in candidato):
                nome_combo = f"COMBO {candidato.upper()}"
                break
                
    # 4. Preços (2x e Valor Total)
    parcela_match = re.search(r'2\s*[xX]\s*R\$\s*([\d.,]+)', texto_completo)
    valor_parcela = parcela_match.group(1) if parcela_match else ""
    
    # Pega todos os valores em R$ para achar o valor cheio (ignora o "Lucre até")
    todos_valores = re.findall(r'R\$\s*([\d.,]+)', texto_completo)
    valor_total = ""
    if len(todos_valores) >= 2:
        # Geralmente o último valor R$ principal é o valor à vista (ex: 371,84)
        for v in reversed(todos_valores):
            if v != valor_parcela and "92,96" not in v:
                valor_total = v
                break
    if not valor_total and todos_valores:
        valor_total = todos_valores[-1]

    # 5. Códigos (ex: 103348 x 1)
    padrao_codigo = re.compile(r'\d{4,7}\s*[xX*]\s*\d+')
    codigos = [t.strip() for t in textos if padrao_codigo.search(t)]
    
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
    
    st.image([img1, img2], caption=["Foto 1 (Dados)", "Foto 2 (Modelo)"], width=250)
    
    if st.button("🚀 Gerar Arte e Embaralhar Códigos", type="primary", use_container_width=True):
        with st.spinner("Lendo informações da Foto 1 e montando na Foto 2..."):
            dados = extrair_dados(np.array(img1))
            
            # Embaralha apenas os códigos
            codigos_embaralhados = dados["codigos"].copy()
            if len(codigos_embaralhados) > 1:
                while codigos_embaralhados == dados["codigos"]:
                    random.shuffle(codigos_embaralhados)
            
            # Prepara a Foto 2 para receber os textos (proporcional ao tamanho dela)
            arte_final = img2.copy()
            W, H = arte_final.size
            draw = ImageDraw.Draw(arte_final)
            
            # Fontes proporcionais ao tamanho da Foto 2 (baseado na largura W)
            f_ciclo = pegar_fonte(int(W * 0.045))
            f_pts = pegar_fonte(int(W * 0.055))
            f_combo = pegar_fonte(int(W * 0.068))
            f_preco = pegar_fonte(int(W * 0.062))
            f_cod = pegar_fonte(int(W * 0.032))
            
            # 1. Escreve o número do CICLO (ao lado direito da palavra CICLO no topo esquerdo)
            draw.text((int(W * 0.175), int(H * 0.015)), dados["ciclo"], fill=(255, 255, 255), font=f_ciclo)
            
            # 2. Escreve o número de PTS (à esquerda da palavra PTS no topo direito)
            bbox_pts = draw.textbbox((0, 0), dados["pts"], font=f_pts)
            larg_pts = bbox_pts[2] - bbox_pts[0]
            draw.text((int(W * 0.835) - larg_pts, int(H * 0.036)), dados["pts"], fill=(255, 255, 255), font=f_pts)
            
            # 3. Atualiza o Nome do Combo (cobre o texto antigo se for diferente de COMBO ATIVAÇÃO)
            if dados["nome_combo"] != "COMBO ATIVAÇÃO":
                draw.rectangle([int(W * 0.15), int(H * 0.12), int(W * 0.85), int(H * 0.19)], fill=(255, 255, 255))
                bbox_c = draw.textbbox((0, 0), dados["nome_combo"], font=f_combo)
                x_combo = (W - (bbox_c[2] - bbox_c[0])) // 2
                draw.text((x_combo, int(H * 0.13)), dados["nome_combo"], fill=(25, 25, 112), font=f_combo)
            
            # 4. Preenche o valor de 2x R$ (logo após o "2xR$" na faixa amarela)
            draw.text((int(W * 0.56), int(H * 0.212)), dados["parcela"], fill=(0, 0, 0), font=f_preco)
            
            # 5. Preenche o valor total R$ (logo após o "R$" na faixa amarela)
            draw.text((int(W * 0.525), int(H * 0.275)), dados["total"], fill=(0, 0, 0), font=f_preco)
            
            # 6. Escreve os CÓDIGOS embaralhados em negrito abaixo de "CÓD"
            y_cod = int(H * 0.265)
            espacamento = int(H * 0.032)
            for cod in codigos_embaralhados:
                draw.text((int(W * 0.035), y_cod), cod, fill=(0, 0, 0), font=f_cod)
                y_cod += espacamento
                
            st.success("Arte gerada com sucesso!")
            st.image(arte_final, caption="Resultado Final", use_container_width=True)
            
            buf = io.BytesIO()
            arte_final.save(buf, format="JPEG", quality=95)
            st.download_button(
                label="⬇️ Baixar Arte Pronta",
                data=buf.getvalue(),
                file_name=f"combo_ciclo_{dados['ciclo']}.jpg",
                mime="image/jpeg",
                use_container_width=True
            )
