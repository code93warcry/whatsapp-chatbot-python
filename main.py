from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager
import time
import logging
import sys

# Configurar logging - escribir a archivo Y consola
import io
log_file = "bot_logs.txt"

# Configurar stdout con UTF-8
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)
print("[INIT] Logs serán escritos en: " + log_file, file=sys.stderr)

# Configuración del navegador
def crear_opciones_chrome():
    options = webdriver.ChromeOptions()
    options.add_argument("--disable-notifications")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-plugins")
    options.add_argument("--disable-background-networking")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    # options.add_argument("--headless")  # Descomentar si quieres sin interfaz
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    return options

def autenticar_whatsapp(driver, timeout=300):
    """Autentica en WhatsApp Web"""
    logger.info("--- ESPERANDO AUTENTICACIÓN ---")
    logger.info("Escanea el código QR en WhatsApp Web...")
    
    autenticado = False
    inicio = time.time()
    
    while not autenticado and (time.time() - inicio) < timeout:
        try:
            driver.find_element(By.XPATH, '//div[@role="main"]')
            logger.info("✓ WhatsApp Web autenticado")
            autenticado = True
            break
        except:
            try:
                qr = driver.find_elements(By.XPATH, '//canvas')
                if not qr:
                    logger.info("✓ QR desapareció - validando interfaz...")
                    time.sleep(5)
                    autenticado = True
                    break
                else:
                    estado = int((time.time() - inicio))
                    logger.debug(f"Esperando QR... ({estado}s)")
            except:
                pass
            time.sleep(3)
    
    return autenticado

def responder_todos_mensajes(driver):
    """Responde automáticamente a TODOS los mensajes entrantes"""
    try:
        # Buscar TODOS los chats
        chats = driver.find_elements(By.XPATH, '//div[@role="row"]')
        
        logger.debug(f"[SCAN] Total de chats encontrados: {len(chats)}")
        
        if not chats:
            logger.debug("[SCAN] No se encontraron chats")
            return False
        
        respuestas_enviadas = 0
        chats_con_notificacion = 0
        
        for idx, chat in enumerate(chats[:25]):
            try:
                # ===== ESTRATEGIA 1: Buscar BADGES con números =====
                tiene_notificacion = False
                numero_mensajes = 0
                
                # Buscar span con números de notificación
                try:
                    # Buscar cualquier span que contenga solo números
                    spans = chat.find_elements(By.XPATH, './/span')
                    for span in spans:
                        texto = span.text.strip()
                        if texto.isdigit() and int(texto) > 0:
                            tiene_notificacion = True
                            numero_mensajes = int(texto)
                            chats_con_notificacion += 1
                            logger.info(f"[DETECT] Chat {idx}: {numero_mensajes} mensajes sin leer")
                            break
                except Exception as e:
                    logger.debug(f"[SCAN] Error buscando spans en chat {idx}: {str(e)[:40]}")
                
                # ===== ESTRATEGIA 2: Buscar por clases de badge =====
                if not tiene_notificacion:
                    try:
                        badges = chat.find_elements(By.XPATH, './/*[contains(@class, "badge") or contains(@class, "notification")]')
                        if badges:
                            for badge in badges:
                                if badge.text.strip():
                                    tiene_notificacion = True
                                    chats_con_notificacion += 1
                                    logger.info(f"[DETECT] Chat {idx}: badge encontrado - {badge.text}")
                                    break
                    except Exception as e:
                        logger.debug(f"[SCAN] Error buscando badges en chat {idx}: {str(e)[:40]}")
                
                if not tiene_notificacion:
                    continue
                
                # Click en el chat
                logger.info(f"[OPEN] Abriendo chat {idx}...")
                try:
                    chat.click()
                    time.sleep(3)
                except Exception as e:
                    logger.warning(f"[ERROR] No se pudo hacer click en chat {idx}: {str(e)[:40]}")
                    continue
                
                # Esperar a que cargue el contenido del chat
                time.sleep(2)
                
                # Buscar la caja de texto con múltiples estrategias
                caja_texto = None
                selectores_caja = [
                    '//div[@role="textbox"]',
                    '//div[@contenteditable="true"]',
                    '//div[@data-tab="10"]//div[@contenteditable="true"]',
                    '//footer//div[@contenteditable="true"]',
                ]
                
                for selector in selectores_caja:
                    try:
                        elementos = driver.find_elements(By.XPATH, selector)
                        if elementos:
                            caja_texto = elementos[-1]  # Usar el último (más probable que sea el input)
                            logger.debug(f"[SELECTOR] Caja encontrada con: {selector[:30]}")
                            break
                    except Exception as e:
                        logger.debug(f"[SELECTOR] Selector {selector[:30]} sin resultados")
                
                if not caja_texto:
                    logger.warning(f"[ERROR] No se encontró caja de texto en chat {idx}")
                    continue
                
                # Verificar que no sea un mensaje duplicado
                try:
                    # Buscar el último mensaje visible
                    mensajes = driver.find_elements(By.XPATH, '//div[@dir="ltr"]//span | //span[@dir="ltr"]')
                    if mensajes:
                        ultimo_msg = mensajes[-1].text.strip()
                        # Si el último mensaje ya contiene parte de nuestra respuesta, saltar
                        if "chatbot de Mauricio" in ultimo_msg:
                            logger.debug(f"[DUPLICATE CHECK] Chat {idx} ya tiene nuestra respuesta")
                            continue
                        logger.debug(f"[MSG CHECK] Último mensaje: {ultimo_msg[:40]}")
                except Exception as e:
                    logger.debug(f"[MSG CHECK] Error verificando duplicados: {str(e)[:40]}")
                
                # Enviar mensaje
                logger.info(f"[SEND] Escribiendo respuesta en chat {idx}...")
                try:
                    caja_texto.click()
                    time.sleep(0.3)
                    caja_texto.clear()
                    time.sleep(0.2)
                    
                    mensaje = "¡Hola! Soy el chatbot de Mauricio. Este es un mensaje automático enviado desde Python con pywhatkit EN ESTE MOMENTO NO PUEDO RESPONDER PERO PRONTO ME COMUNICARE CONTIGO ¡GRACIAS!."
                    caja_texto.send_keys(mensaje)
                    time.sleep(0.5)
                    caja_texto.send_keys(Keys.ENTER)
                    
                    logger.info(f"[SUCCESS] Respuesta enviada a chat {idx}")
                    respuestas_enviadas += 1
                    time.sleep(2)
                    
                except Exception as e:
                    logger.error(f"[ERROR] Error al enviar mensaje: {str(e)[:60]}")
                    continue
                
            except Exception as e:
                logger.debug(f"[ERROR] Error procesando chat {idx}: {str(e)[:60]}")
                continue
        
        if chats_con_notificacion > 0:
            logger.info(f"[RESULT] Chats con notificacion: {chats_con_notificacion}, Respuestas enviadas: {respuestas_enviadas}")
        else:
            logger.debug(f"[SCAN] No se encontraron chats con notificaciones en esta pasada")
        
        return respuestas_enviadas > 0
        
    except Exception as e:
        logger.error(f"[ERROR GENERAL] {str(e)[:80]}")
        return False

def iniciar_bot():
    """Inicia el bot con manejo de errores y reintentos"""
    reintentos = 0
    max_reintentos = 3
    
    while reintentos < max_reintentos:
        driver = None
        try:
            reintentos += 1
            logger.info(f"=== INTENTO {reintentos}/{max_reintentos} ===")
            
            logger.info("Inicializando Chrome...")
            options = crear_opciones_chrome()
            driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
            driver.get("https://web.whatsapp.com")
            
            time.sleep(5)
            
            if not autenticar_whatsapp(driver, timeout=300):
                logger.error("Autenticación fallida")
                if driver:
                    driver.quit()
                continue
            
            time.sleep(10)
            logger.info("=== CHATBOT ACTIVADO ===")
            logger.info("Respondiendo a mensajes cada 5 segundos...")
            
            contador_ciclos = 0
            while True:
                contador_ciclos += 1
                try:
                    responder_todos_mensajes(driver)
                    
                    if contador_ciclos % 12 == 0:
                        logger.info(f"Bot activo ({contador_ciclos * 5}s)")
                    
                    time.sleep(5)
                    
                except KeyboardInterrupt:
                    logger.info("Bot detenido por usuario")
                    driver.quit()
                    sys.exit(0)
                except WebDriverException:
                    logger.warning("Conexión perdida, reiniciando...")
                    break
                except Exception as e:
                    logger.debug(f"Error ciclo: {str(e)[:50]}")
                    time.sleep(2)
        
        except TimeoutException:
            logger.error("Timeout de Selenium")
            if driver:
                try:
                    driver.quit()
                except:
                    pass
        except WebDriverException as e:
            logger.error(f"Error WebDriver: {str(e)[:50]}")
        except Exception as e:
            logger.error(f"Error inesperado: {str(e)[:100]}")
        finally:
            if driver:
                try:
                    driver.quit()
                except:
                    pass
    
    logger.error("Bot falló después de 3 intentos")

if __name__ == "__main__":
    try:
        iniciar_bot()
    except KeyboardInterrupt:
        logger.info("Bot interrumpido")
    except Exception as e:
        logger.error(f"Error fatal: {e}")
