import cv2      # Untuk mengakses kamera dan processing video
import mediapipe as mp      # Untuk deteksi tangan dan landmark
import pyautogui        # Untuk kontrol mouse dan keyboard
import numpy as np       # Untuk operasi matematika
import tkinter as tk      # Untuk membuat GUI
from threading import Thread        # Untuk menjalankan kamera di background
from PIL import Image, ImageTk      # Untuk menjalankan kamera di background
import time

#=====================================================================================================
# Optional voice recognition 

# "Mencoba mengaktifkan fitur suara. 
# Jika library tidak terinstall, program tetap jalan tanpa fitur suara."
try:
    import speech_recognition as sr
    VOICE_ENABLED = True
except ImportError:
    VOICE_ENABLED = False
    print("Voice recognition not available (PyAudio not installed)")

#======================================================================================================
# Nonaktifkan fitur pengaman PyAutoGUI biar lebih respon
pyautogui.FAILSAFE = False      # Nonaktifkan safety (tidak berhenti saat mouse di pojok)
pyautogui.PAUSE = 0     # Tidak ada delay antar command

#=====================================================================================================
# ================= Setingan gui =================
root = tk.Tk()
root.title("Virtual Mouse + Voice Keyboard")
root.geometry("900x600")

label_status = tk.Label(root, text="Status: -", font=("Helvetica", 14))  # Menampilkan status aksi (Klik, Scroll, dll)
label_status.pack(pady=5)

label_position = tk.Label(root, text="Posisi: -, -", font=("Helvetica", 12)) # Menampilkan posisi tangan
label_position.pack(pady=5)

video_label = tk.Label(root)         # Menampilkan video kamera
video_label.pack()

#=====================================================================================================
# ================= Inputan Suara =================
if VOICE_ENABLED:       #cek microprhone
    recognizer = sr.Recognizer()
    try:
        mic = sr.Microphone()
    except:
        VOICE_ENABLED = False
        print("Microphone not available")

def voice_to_text_with_commands(): #cek voice
    if not VOICE_ENABLED:
        return "Voice Not Available"
    
    try:
        with mic as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.2)
            audio = recognizer.listen(source, timeout=2, phrase_time_limit=4)
            #buka mic sebagai sumber audio dan kalibrasi noise nya 2 detik buat kalibrasi
            #deteksi dan rekam 4 detik maks

        try:
            text = recognizer.recognize_google(audio, language="id-ID").lower()
            # Kirim audio ke Google Speech Recognition,bahasa dan character huruf
            
            if "hapus" in text and "semua" not in text:
                pyautogui.press('backspace') #deteksi untuk baskpace
                return "Hapus 1 Karakter"
            elif "hapus semua" in text or "hapus semuanya" in text:
                pyautogui.hotkey('ctrl', 'a')
                time.sleep(0.05)                    #deteksi delete
                pyautogui.press('backspace')
                return "Hapus Semua"
            else:
                pyautogui.write(text + " ")         #olah kata selain hapus
                return f"Voice Input: {text}"
        except sr.UnknownValueError:
            return "Suara Tidak Jelas"
        except sr.RequestError:
            return "Error Koneksi"
    except sr.WaitTimeoutError:
        return "Timeout - Tidak Ada Suara"
    except Exception as e:
        return "Voice Error"
    
#=====================================================================================================
# ================= MAIN FUNCTION =================
def run_virtual_mouse():
    wCam, hCam = 320, 240 
    frameR = 50 #pengurangan frame agar kursor tidak mepet ke pojok
    smoothening = 5  
    plocX, plocY = 0, 0     #penyesuaian posisi mouse
    last_click_time = 0
    last_voice_time = 0     #pengaturan jeda nya
    last_scroll_time = 0  
    last_gesture_time = 0       
    current_gesture = None #tracking gesture
    click_lock = False  # Lock untuk mencegah scroll saat klik

#=====================================================================================================
    # OPTIMALKAN PERFORMA
    frame_count = 0 # Penghitung frame yang sudah diproses
    gui_update_interval = 5  # GUI updates
    last_status = "-"   # Menyimpan status terakhir yang ditampilkan di GUI
    last_pos = ("-", "-")   # Menyimpan posisi terakhir kursor (x, y)
    
    # UNTUK OPTIMALAN SCROLL
    scroll_cooldown = 0.15  # respon
    scroll_sensitivity = 18  # sensitivity
    
    #konfigurasi kamera
    cap = cv2.VideoCapture(0)   # Membuka kamera default (index 0 = kamera pertama)
    if not cap.isOpened():  # Mengecek apakah kamera berhasil dibuka
        print("ERROR: Cannot open camera")  # Tampilkan error jika kamera gagal dibuka
        return
    
    cap.set(3, wCam)    # Mengatur lebar resolusi kamera (property ID 3 = WIDTH)
    cap.set(4, hCam)    # Mengatur tinggi resolusi kamera (property ID 4 = HEIGHT)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1) # Buffer hanya 1 frame agar tidak ada delay/lag
    cap.set(cv2.CAP_PROP_FPS, 30)  # Limit camera FPS 30

    mpHands = mp.solutions.hands    # Mengakses modul deteksi tangan dari MediaPipe
    hands = mpHands.Hands(  
        max_num_hands=1,    # Hanya deteksi 1 tangan (lebih ringan dari 2)
        min_detection_confidence=0.6,   # Minimal 60% keyakinan untuk mendeteksi tangan baru
        min_tracking_confidence=0.4,     # Minimal 40% keyakinan untuk melanjutkan tracking tangan
        model_complexity=0      # Gunakan model paling ringan (0=lite, 1=full)
    )
    mpDraw = mp.solutions.drawing_utils     # Utilitas untuk menggambar landmark di atas frame

    # ===== UKURAN LAYAR ===
    screenW, screenH = pyautogui.size() # Mendapatkan resolusi layar monitor (lebar x tinggi)

    # ===== FUNGSI DETEKSI POSISI TANGAN =====
    def find_position(img):
        imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)   # Konversi BGR (OpenCV) ke RGB (MediaPipe)
        results = hands.process(imgRGB)  # Proses frame untuk mendeteksi tangan
        lmList = [] # List kosong untuk menyimpan landmark

        if results.multi_hand_landmarks:
            handLms = results.multi_hand_landmarks[0]   # Jika ada tangan yang terdeteksi
            h, w, _ = img.shape      # Ambil tangan pertama saja
            # landmark yang diperlukan
            for id in [4, 8, 12, 20, 6, 10, 14, 18, 3]:  # Point landmark Loop hanya 9 landmark penting
            # 4=ibu jari, 8=telunjuk, 12=tengah, 20=kelingking, dll
                lm = handLms.landmark[id]   # Ambil landmark berdasarkan ID
                cx, cy = int(lm.x * w), int(lm.y * h)   # Konversi koordinat relatif ke piksel
                lmList.append((id, cx, cy))  # Simpan (id, x, y) ke list
            
            # Draw landmarks only occasionally for performance
            if frame_count % 3 == 0:     # Gambar landmark hanya setiap 3 frame
                mpDraw.draw_landmarks(img, handLms, mpHands.HAND_CONNECTIONS)    # Gambar titik & garis
        return lmList, img  # Kembalikan list landmark dan frame yang sudah dianotasi
    
# ===== FUNGSI HITUNG JARAK CEPAT =====
    def distance_fast(p1, p2):
        return abs(p1[0] - p2[0]) + abs(p1[1] - p2[1]) 
    # Menggunakan Manhattan Distance (|x1-x2| + |y1-y2|) bukan Euclidean
    # Lebih cepat karena tidak perlu operasi kuadrat dan akar 

# ===== FUNGSI DETEKSI GESTURE KEPALAN TANGAN =====
    def is_fist(lmList):
        if len(lmList) < 9:     # Pastikan minimal 9 landmark tersedia
            return False     # Jika kurang, bukan kepalan (data tidak cukup)
        
        lm_dict = {lm[0]: lm for lm in lmList}  # Ubah list ke dict agar akses by ID lebih cepat
        fingers_closed = 0   # Penghitung berapa jari yang menekuk
        
        #Periksa jari
         # Cek jari telunjuk: ujung (8) lebih rendah dari sendi tengah (6) = menekuk
        if 8 in lm_dict and 6 in lm_dict and lm_dict[8][2] > lm_dict[6][2]:
            fingers_closed += 1
         # Cek jari tengah: ujung (12) lebih rendah dari sendi tengah (10) = menekuk
        if 12 in lm_dict and 10 in lm_dict and lm_dict[12][2] > lm_dict[10][2]:
            fingers_closed += 1
         # Cek jari kelingking: ujung (20) lebih rendah dari sendi tengah (18) = menekuk
        if 20 in lm_dict and 18 in lm_dict and lm_dict[20][2] > lm_dict[18][2]:
            fingers_closed += 1
        # Cek ibu jari: ujung (4) lebih ke kiri dari sendi (3) = menekuk ke dalam
        if 4 in lm_dict and 3 in lm_dict and lm_dict[4][1] < lm_dict[3][1]:
            fingers_closed += 1
        
        return fingers_closed >= 3  # Kepalan terdeteksi jika minimal 3 dari 4 jari menekuk

# ===== FUNGSI UPDATE TEKS GUI =====
    def update_gui_async(status, pos):
        label_status.config(text=f"Status: {status}")   # Update label status di GUI
        label_position.config(text=f"Posisi: {pos[0]}, {pos[1]}")    # Update label posisi kursor

    def update_video_frame(img):
        try:
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)  # Konversi warna BGR ke RGB
            img_pil = Image.fromarray(img_rgb)  # Konversi array numpy ke objek PIL Image
            img_resized = img_pil.resize((640, 480), Image.BILINEAR)    # Resize ke 640x480 dengan interpolasi bilinear
            img_tk = ImageTk.PhotoImage(image=img_resized)    # Konversi PIL Image ke format Tkinter
            video_label.imgtk = img_tk  # Simpan referensi agar tidak di-garbage collect
            video_label.configure(image=img_tk) # Tampilkan gambar di label Tkinter
        except Exception as e:
            print(f"Video update error: {e}")   # Cetak error jika update gagal

# ===== LOOP UTAMA =====
    while root.winfo_exists():  # Jalankan selama jendela GUI masih ada/terbuka
        try:
            success, img = cap.read()   # Baca satu frame dari kamera
            if not success: # Jika frame gagal dibaca
                print("Cannot read from camera") 
                time.sleep(0.1)  # Tunggu 100ms sebelum coba lagi
                continue        # Ulangi loop dari awal
        except Exception as e:
            print(f"Camera error: {e}")
            time.sleep(0.1)  # Tunggu 100ms jika ada exception
            continue

        img = cv2.flip(img, 1)  # Mirror/flip horizontal (agar gerakan tangan tidak terbalik)
        lmList, img = find_position(img)     # Deteksi tangan dan dapatkan list landmark

        status = "-"      # Reset status ke default setiap frame
        pos = ("-", "-")    # Reset posisi ke default setiap frame

        if lmList:  # Jika ada tangan terdeteksi
            lm_dict = {lm[0]: lm for lm in lmList}  # Buat dictionary dari landmark untuk akses cepat
            
            if 8 not in lm_dict or 4 not in lm_dict:    # Pastikan telunjuk (8) dan ibu jari (4) ada
                continue    # Skip frame ini jika landmark penting tidak ditemukan
                
            x_index, y_index = lm_dict[8][1:]    # Ambil koordinat x,y ujung telunjuk
            x_thumb, y_thumb = lm_dict[4][1:]   # Ambil koordinat x,y ujung ibu jari
            
            pos = (x_index, y_index)    # Set posisi kursor berdasarkan posisi telunjuk
            now = time.time()   # Catat waktu sekarang (untuk cooldown gesture)
            gesture_detected = False    # Flag penanda apakah gesture terdeteksi di frame ini
        
            
            # Hitung Jarak
            dist_click = distance_fast((x_index, y_index), (x_thumb, y_thumb))   # Hitung jarak antara ujung telunjuk dan ibu jari (untuk deteksi klik)
            

            # Check kunci klik, Hapus click_lock jika sudah lebih dari 0.4 detik sejak klik terakhir
            if click_lock and now - last_click_time > 0.4:  
                click_lock = False  # Buka kunci agar klik berikutnya bisa diproses
            

            # ===== PRIORITY 1: KLIK (dengan lock mechanism) =====
            if dist_click < 25: # Jika jarak telunjuk-ibu jari kurang dari 25 piksel = gesture klik
                gesture_detected = True
                current_gesture = "click"
                click_lock = True  # Aktifkan lock/ Kunci agar tidak terjadi klik ganda yang tidak disengaja
                
                if now - last_gesture_time > 0.2:   # Cooldown 200ms antar gesture
                    if now - last_click_time < 0.3:     # Jika klik kedua dalam 300ms = double click
                        pyautogui.doubleClick(_pause=False) # Eksekusi double click (tanpa delay internal)
                        status = "Double Klik"
                    else:
                        pyautogui.click(_pause=False)   # Eksekusi single click (tanpa delay internal)
                        status = "Klik"
                    last_click_time = now   # Catat waktu klik terakhir
                    last_gesture_time = now # Catat waktu gesture terakhir
                    time.sleep(0.12)    # Tunggu 120ms untuk stabilkan gesture sebelum lanjut

            # ===== PRIORITY 2: SCROLL (blocked saat click_lock aktif) =====
            elif 12 in lm_dict and now - last_scroll_time > scroll_cooldown and not click_lock:
                # elif = hanya dijalankan jika Priority 1 (klik) tidak terdeteksi
                # 12 in lm_dict         = pastikan landmark jari tengah tersedia
                # now - last_scroll_time > scroll_cooldown = tunggu cooldown 0.15 detik antar scroll
                # not click_lock        = scroll tidak boleh jalan saat klik sedang aktif

                x_middle, y_middle = lm_dict[12][1:]    # Ambil koordinat x,y ujung jari tengah (landmark 12)
                y_diff = y_index - y_middle  # Selisih vertikal antara telunjuk dan jari tengah
                
                
                # Scroll dengan threshold yang balance
                if abs(y_diff) > scroll_sensitivity and dist_click > 45:    
                    gesture_detected = True # Tandai bahwa gesture scroll terdeteksi
                    current_gesture = "scroll"  # Set gesture aktif menjadi scroll
                    # abs(y_diff) > scroll_sensitivity = gerakan harus cukup besar (>18px) agar tidak sensitif
                    # dist_click > 45 = ibu jari dan telunjuk harus JAUH (tangan terbuka, bukan posisi klik)

                    if y_diff < 0:  # Jika telunjuk LEBIH TINGGI dari jari tengah
                        pyautogui.scroll(20)    # Scroll ke atas sebesar 20 unit
                        status = "Scroll Naik"
                    else:  # Telunjuk di BAWAH tengah = Scroll Turun
                        pyautogui.scroll(-22)  # Jika telunjuk LEBIH RENDAH dari jari tengah
                        status = "Scroll Turun"
                    
                    last_scroll_time = now  # Catat waktu scroll terakhir untuk cooldown berikutnya
                    last_gesture_time = now # Catat waktu gesture terakhir
                    time.sleep(0.05)    # Jeda 50ms agar scroll tidak terlalu cepat/loncat

            # ===== PRIORITY 3: MENGGENGAM = ENTER =====
            elif is_fist(lmList):   # Panggil fungsi is_fist() untuk cek apakah tangan mengepal
                gesture_detected = True
                current_gesture = "fist"    # Set gesture aktif menjadi fist (kepalan)

                if now - last_gesture_time > 0.5:   # Cooldown 500ms agar Enter tidak tertekan berkali-kali
                    pyautogui.press('enter')    # Simulasi penekanan tombol Enter pada keyboard
                    status = "Enter"        # Update status tampilan
                    last_gesture_time = now # Catat waktu gesture untuk cooldown berikutnya
                    time.sleep(0.15)    # Jeda 150ms untuk stabilkan sebelum lanjut

            # ===== PRIORITY 4: VOICE MODE =====
            elif VOICE_ENABLED and 20 in lm_dict:
                # VOICE_ENABLED = flag global apakah fitur voice diaktifkan user
                # 20 in lm_dict = pastikan landmark kelingking tersedia

                x_pinky, y_pinky = lm_dict[20][1:]  # Ambil koordinat x,y ujung kelingking (landmark 20)
                dist_voice = distance_fast((x_thumb, y_thumb), (x_pinky, y_pinky))  # Hitung jarak Manhattan antara ujung ibu jari dan ujung kelingking
                
                if dist_voice < 30:
                    gesture_detected = True # Jika ibu jari dan kelingking sangat dekat (gesture "telepon")
                    current_gesture = "voice"   
                    if now - last_voice_time > 2:   # Set gesture aktif menjadi voice
                        try:
                            status = voice_to_text_with_commands()
                        except Exception as e:
                            status = "Voice Error"
                        last_voice_time = now
                        last_gesture_time = now

            # ===== DEFAULT: GERAK KURSOR =====
            if not gesture_detected or current_gesture in ["move", None]:
                x3 = np.interp(x_index, (frameR, wCam - frameR), (0, screenW))
                y3 = np.interp(y_index, (frameR, hCam - frameR), (0, screenH))
                clocX = plocX + (x3 - plocX) / smoothening
                clocY = plocY + (y3 - plocY) / smoothening
                
                pyautogui.moveTo(int(clocX), int(clocY), _pause=False)
                plocX, plocY = clocX, clocY
                if status == "-":
                    status = "Gerak"
                current_gesture = "move"

        # Optimalisasi GUI updates
        frame_count += 1
        if frame_count % gui_update_interval == 0:
            if status != last_status or pos != last_pos:
                try:
                    root.after(0, update_gui_async, status, pos)
                except:
                    pass
                last_status = status
                last_pos = pos
        
        # Perbarui vidio setiap frame
        try:
            root.after(0, update_video_frame, img)
        except:
            pass
        
        # pengaturan waktu frame
        time.sleep(0.015)

    cap.release()
    cv2.destroyAllWindows()

#=====================================================================================================
# ================= THREAD =================
thread = Thread(target=run_virtual_mouse)
thread.daemon = True
thread.start()

root.mainloop()