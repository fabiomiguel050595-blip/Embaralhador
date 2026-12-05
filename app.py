import streamlit as st
import easyocr
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import random
import re
import io

# Configuração da página para ficar boa no celular
st.set_page_config(page_title="Embaralhador de Códigos", layout="centered")

st.title("🔀 Embaralhar Códigos")
st.write("Envie a imagem do combo para alterar a ordem dos códigos automaticamente.")

# Carrega o leitor de texto (OCR) apenas uma vez para ser mais rápido
@st.cache_resource
def carregar_ocr():
    return easyocr.Reader(['pt'], gpu=False)

reader = carregar_ocr()

# Botão de upload otimizado para celular
arquivo = st.file_uploader("Toque para escolher a foto da galeria", type=["jpg", "jpeg", "png"])

if arquivo is not None:
    # Converte a imagem enviada para o formato que o Python lê
    imagem_pil = Image.open(arquivo).convert("RGB")
    imagem_np = np.array(imagem_pil)
    
    st.image(imagem_pil, caption="Imagem Original", use_container_width=True)
    
    if st.button("🎲 Embaralhar Códigos Agora", type="primary", use_container_width=True):
        with st.spinner("Procurando códigos na imagem..."):
            # 1. Lê todos os textos da imagem
            resultados = reader.readtext(imagem_np)
            
            codigos_encontrados = []
            
            # 2. Filtra apenas o que parece ser código de produto (ex: 5 ou 6 dígitos + x 1)
            padrao_codigo = re.compile(r'\d{4,7}\s*[xX*]\s*\d+')
            
            for (bbox, texto, prob) in resultados:
                if padrao_codigo.search(texto):
                    # Pega as coordenadas da caixa onde o texto está
                    (tl, tr, br, bl) = bbox
                    x_min = int(min(tl[0], bl[0]))
                    y_min = int(min(tl[1], tr[1]))
                    x_max = int(max(tr[0], br[0]))
                    y_max = int(max(bl[1], br[1]))
                    
                    codigos_encontrados.append({
                        'texto': texto,
                        'box': (x_min, y_min, x_max, y_max),
                        'altura': y_max - y_min
                    })
            
            if len(codigos_encontrados) < 2:
                st.error("Não encontrei códigos suficientes para embaralhar nesta imagem. Tente uma foto mais nítida.")
            else:
                # 3. Separa os textos e embaralha a ordem
                textos = [item['texto'] for item in codigos_encontrados]
                textos_embaralhados = textos.copy()
                
                # Garante que a nova ordem seja diferente da original
                while textos_embaralhados == textos:
                    random.shuffle(textos_embaralhados)
                
                # 4. Prepara a imagem para edição
                img_editada = imagem_np.copy()
                
                # Apaga os textos antigos copiando a cor da borda de cada código
                for item in codigos_encontrados:
                    x1, y1, x2, y2 = item['box']
                    # Pega uma amostra de cor logo acima ou ao lado do texto para cobrir o fundo
                    cor_fundo = img_editada[max(0, y1-3), max(0, x1-3)].tolist()
                    cv2.rectangle(img_editada, (x1-2, y1-2), (x2+2, y2+2), cor_fundo, -1)
                
                # Volta para o formato Pillow para escrever o novo texto
                img_final_pil = Image.fromarray(img_editada)
                draw = ImageDraw.Draw(img_final_pil)
                
                # 5. Escreve os códigos embaralhados nas posições originais
                for i, item in enumerate(codigos_encontrados):
                    x1, y1, x2, y2 = item['box']
                    altura_fonte = int(item['altura'] * 0.85)
                    
                    try:
                        # Tenta carregar fonte padrão do sistema Linux (usado no Streamlit Cloud)
                        fonte = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", altura_fonte)
                    except:
                        fonte = ImageFont.load_default()
                        
                    draw.text((x1, y1), textos_embaralhados[i], fill=(30, 30, 30), font=fonte)
                
                st.success(f"Pronto! {len(codigos_encontrados)} códigos foram embaralhados.")
                st.image(img_final_pil, caption="Imagem Pronta", use_container_width=True)
                
                # 6. Prepara o botão de download para o celular
                buf = io.BytesIO()
                img_final_pil.save(buf, format="JPEG", quality=95)
                byte_im = buf.getvalue()
                
                st.download_button(
                    label="⬇️ Baixar Imagem Pronta",
                    data=byte_im,
                    file_name="combo_embaralhado.jpg",
                    mime="image/jpeg",
                    use_container_width=True
                )
