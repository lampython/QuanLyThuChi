// =========================================================================
// MODULE: INVOICE SCANNER (QUÉT HÓA ĐƠN & BILL AI CHUYÊN SÂU)
// Công nghệ bóc tách hóa đơn thông minh bằng AI Vision
// Hỗ trợ Ảnh, PDF đa trang, Clipboard Ctrl+V, Split-View Zoom/Pan & Math Audit
// =========================================================================

const InvoiceScanner = {
    // Trạng thái hiện tại
    currentData: null,
    currentImages: [],
    currentPageIdx: 0,
    currentRotation: 0,
    zoomScale: 1.0,
    panX: 0,
    panY: 0,
    isDragging: false,
    dragStartX: 0,
    dragStartY: 0,
    lastFile: null,
    lastBase64: null,
    isScanning: false,
    _pendingMediaAction: null,
    _cameraStream: null,
    _cameraFacingMode: 'environment',

    // Khởi tạo các sự kiện toàn cục
    init() {
        this.bindGlobalEvents();
        this.bindCameraPermissionModal();
        this.bindInAppCameraEvents();
        this.checkServerStatus();
        this.checkPendingCameraReturnRecovery();
    },

    checkPendingCameraReturnRecovery() {
        try {
            const rawTs = sessionStorage.getItem('sothuchi_pending_scan_return');
            if (!rawTs) return;
            sessionStorage.removeItem('sothuchi_pending_scan_return');
            const ageMs = Date.now() - Number(rawTs);
            if (ageMs >= 0 && ageMs < 90000) {
                setTimeout(() => {
                    this.openModal();
                    if (typeof window.showToast === 'function') {
                        window.showToast('⚠️ Trình duyệt vừa tải lại khi dùng cam ngoài. Bấm Chụp Bằng Camera để chụp trực tiếp trong app!', 5000);
                    }
                }, 350);
            }
        } catch (e) {}
    },

    _openNativePicker(inputId) {
        try {
            window.__pendingMediaPickerReturn = true;
            sessionStorage.setItem('sothuchi_pending_scan_return', String(Date.now()));
            const onFocusCleanup = () => {
                window.removeEventListener('focus', onFocusCleanup);
                setTimeout(() => {
                    window.__pendingMediaPickerReturn = false;
                    sessionStorage.removeItem('sothuchi_pending_scan_return');
                }, 600);
            };
            window.addEventListener('focus', onFocusCleanup, { once: true });
        } catch (e) {}
        document.getElementById(inputId)?.click();
    },

    bindInAppCameraEvents() {
        const modal = document.getElementById('inAppCameraModal');
        document.getElementById('closeInAppCameraBtn')?.addEventListener('click', () => this.closeInAppCameraModal());
        document.getElementById('btnSwitchCameraFacing')?.addEventListener('click', () => {
            this._cameraFacingMode = this._cameraFacingMode === 'environment' ? 'user' : 'environment';
            this.startInAppCameraStream();
        });
        document.getElementById('btnCaptureCameraPhoto')?.addEventListener('click', () => this.captureFromInAppCamera());
        document.getElementById('btnCameraPickGallery')?.addEventListener('click', () => {
            this.closeInAppCameraModal();
            this._openNativePicker('fileInvoiceInput');
        });
        document.getElementById('btnCameraNativeFallback')?.addEventListener('click', () => {
            this.closeInAppCameraModal();
            this._openNativePicker('cameraInvoiceInput');
        });
        modal?.addEventListener('click', (e) => {
            if (e.target === modal) this.closeInAppCameraModal();
        });
    },

    stopInAppCameraStream() {
        if (this._cameraStream) {
            try {
                this._cameraStream.getTracks().forEach(t => t.stop());
            } catch (e) {}
            this._cameraStream = null;
        }
        const video = document.getElementById('inAppCameraVideo');
        if (video) {
            try { video.srcObject = null; } catch (e) {}
        }
    },

    closeInAppCameraModal() {
        this.stopInAppCameraStream();
        document.getElementById('inAppCameraModal')?.classList.remove('active');
    },

    async startInAppCameraStream() {
        this.stopInAppCameraStream();
        const video = document.getElementById('inAppCameraVideo');
        if (!video || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            throw new Error('CAMERA_UNSUPPORTED');
        }
        const facing = this._cameraFacingMode || 'environment';
        const attempts = [
            { video: { facingMode: { ideal: facing }, width: { ideal: 1920 }, height: { ideal: 1080 } }, audio: false },
            { video: { facingMode: facing }, audio: false },
            { video: true, audio: false }
        ];
        let stream = null;
        let lastErr = null;
        for (const constraints of attempts) {
            try {
                stream = await navigator.mediaDevices.getUserMedia(constraints);
                break;
            } catch (err) {
                lastErr = err;
            }
        }
        if (!stream) {
            throw lastErr || new Error('CAMERA_UNAVAILABLE');
        }
        this._cameraStream = stream;
        localStorage.setItem('sothuchi_camera_granted', 'true');
        localStorage.setItem('sothuchi_photo_access_ack', 'true');
        video.srcObject = stream;
        await video.play().catch(() => {});
    },

    async openInAppCamera() {
        const camModal = document.getElementById('inAppCameraModal');
        const scanModal = document.getElementById('invoiceScanModal');
        if (scanModal) {
            scanModal.classList.add('active');
            document.body.classList.add('modal-open');
        }
        if (!camModal || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            this._openNativePicker('cameraInvoiceInput');
            return;
        }
        camModal.classList.add('active');
        try {
            await this.startInAppCameraStream();
        } catch (err) {
            console.warn('[InvoiceScanner] WebRTC Camera fallback:', err);
            this.closeInAppCameraModal();
            if (typeof window.showToast === 'function') {
                window.showToast('📷 Chuyển sang máy ảnh thiết bị...');
            }
            this._openNativePicker('cameraInvoiceInput');
        }
    },

    async captureFromInAppCamera() {
        const video = document.getElementById('inAppCameraVideo');
        const canvas = document.getElementById('inAppCameraCanvas');
        if (!video || !canvas) return;

        let vw = video.videoWidth || 0;
        let vh = video.videoHeight || 0;
        if (!vw || !vh) {
            await new Promise(r => setTimeout(r, 250));
            vw = video.videoWidth || 0;
            vh = video.videoHeight || 0;
        }
        if (!vw || !vh) {
            if (typeof window.showToast === 'function') {
                window.showToast('⏳ Camera đang khởi tạo, vui lòng bấm chụp lại sau 1 giây!');
            }
            return;
        }

        const maxEdge = 1600;
        const scale = Math.min(1, maxEdge / Math.max(vw, vh));
        canvas.width = Math.max(1, Math.round(vw * scale));
        canvas.height = Math.max(1, Math.round(vh * scale));

        const ctx = canvas.getContext('2d');
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

        const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.88));
        if (!blob) {
            if (typeof window.showToast === 'function') {
                window.showToast('⚠️ Không thể lưu khung hình, thử lại giúp Sếp nhé!');
            }
            return;
        }

        this.closeInAppCameraModal();
        const scanModal = document.getElementById('invoiceScanModal');
        if (scanModal) {
            scanModal.classList.add('active');
            document.body.classList.add('modal-open');
        }
        const filename = `camera_bill_${Date.now()}.jpg`;
        await this.processBlobFile(blob, filename);
    },

    bindCameraPermissionModal() {
        const modal = document.getElementById('cameraPermissionModal');
        const btnGrant = document.getElementById('btnGrantCameraPermission');
        const btnPhotoOnly = document.getElementById('btnChoosePhotoOnly');
        const btnClose = document.getElementById('closeCameraModalBtn');
        const iosHint = document.getElementById('cameraIosInstructions');

        const closeCamModal = () => {
            modal?.classList.remove('active');
        };

        btnClose?.addEventListener('click', () => {
            this._pendingMediaAction = null;
            closeCamModal();
        });

        modal?.addEventListener('click', (e) => {
            if (e.target === modal) {
                this._pendingMediaAction = null;
                closeCamModal();
            }
        });

        btnPhotoOnly?.addEventListener('click', () => {
            localStorage.setItem('sothuchi_photo_access_ack', 'true');
            closeCamModal();
            const act = this._pendingMediaAction;
            this._pendingMediaAction = null;
            if (typeof act === 'function') act('file');
        });

        btnGrant?.addEventListener('click', async () => {
            if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
                localStorage.setItem('sothuchi_photo_access_ack', 'true');
                closeCamModal();
                const act = this._pendingMediaAction;
                this._pendingMediaAction = null;
                if (typeof act === 'function') act('file');
                return;
            }
            try {
                const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
                stream.getTracks().forEach(t => t.stop());
                localStorage.setItem('sothuchi_camera_granted', 'true');
                localStorage.setItem('sothuchi_photo_access_ack', 'true');
                if (iosHint) iosHint.style.display = 'none';
                closeCamModal();
                if (typeof window.showToast === 'function') {
                    window.showToast('📷 Đã cấp quyền Camera & Ảnh!');
                }
                const act = this._pendingMediaAction;
                this._pendingMediaAction = null;
                if (typeof act === 'function') act('camera');
            } catch (err) {
                console.warn('Camera permission denied:', err);
                if (iosHint) iosHint.style.display = 'block';
                if (typeof window.showToast === 'function') {
                    window.showToast('⚠️ Chưa bật quyền Camera. Bạn vẫn có thể chọn ảnh từ máy!');
                }
            }
        });
    },

    hasCameraOrPhotoPermission(requireCamera = false) {
        if (localStorage.getItem('sothuchi_camera_granted') === 'true') return true;
        if (!requireCamera && localStorage.getItem('sothuchi_photo_access_ack') === 'true') return true;
        return false;
    },

    async checkBrowserCameraGrantedAsync() {
        if (localStorage.getItem('sothuchi_camera_granted') === 'true') return true;
        if (navigator.permissions && navigator.permissions.query) {
            try {
                const st = await navigator.permissions.query({ name: 'camera' });
                if (st.state === 'granted') {
                    localStorage.setItem('sothuchi_camera_granted', 'true');
                    localStorage.setItem('sothuchi_photo_access_ack', 'true');
                    return true;
                }
            } catch (e) {}
        }
        return false;
    },

    triggerSelectFile() {
        if (this.hasCameraOrPhotoPermission(false)) {
            this._openNativePicker('fileInvoiceInput');
            return;
        }
        this.checkBrowserCameraGrantedAsync().then((granted) => {
            if (granted) {
                this._openNativePicker('fileInvoiceInput');
                return;
            }
            this._pendingMediaAction = () => this._openNativePicker('fileInvoiceInput');
            document.getElementById('cameraPermissionModal')?.classList.add('active');
        });
    },

    triggerCameraCapture() {
        if (this.hasCameraOrPhotoPermission(true)) {
            this.openInAppCamera();
            return;
        }
        this.checkBrowserCameraGrantedAsync().then((granted) => {
            if (granted) {
                this.openInAppCamera();
                return;
            }
            this._pendingMediaAction = (mode) => {
                if (mode === 'camera') this.openInAppCamera();
                else this._openNativePicker('fileInvoiceInput');
            };
            document.getElementById('cameraPermissionModal')?.classList.add('active');
        });
    },

    isLocalBackendAvailable() {
        const host = window.location.hostname;
        return host === 'localhost' || host === '127.0.0.1' || window.location.port === '5188';
    },

    async checkServerStatus() {
        if (!this.isLocalBackendAvailable()) return;
        try {
            const res = await fetch('/api/status');
            if (res.ok) {
                const info = await res.json();
                console.log('[InvoiceScanner] Kết nối backend thành công:', info);
            }
        } catch (e) {
            console.log('[InvoiceScanner] Backend local chưa mở hoặc chạy ở chế độ Static PWA.');
        }
    },

    bindGlobalEvents() {
        // Hỗ trợ dán ảnh bằng Ctrl + V trên toàn trang
        window.addEventListener('paste', (e) => {
            const items = (e.clipboardData || e.originalEvent.clipboardData)?.items;
            if (!items) return;

            for (let i = 0; i < items.length; i++) {
                if (items[i].type.indexOf('image') !== -1) {
                    const blob = items[i].getAsFile();
                    if (blob) {
                        e.preventDefault();
                        this.openModal();
                        this.processBlobFile(blob, 'clipboard_invoice_' + Date.now() + '.png');
                        break;
                    }
                }
            }
        });
    },

    // Đọc Gemini API Key thống nhất giữa app.js và invoice-scanner.js
    getGeminiApiKey() {
        return (localStorage.getItem('sothuchi_gemini_api_key') || localStorage.getItem('smartfinance_gemini_api_key') || '').trim();
    },

    // Helper thoát HTML an toàn
    safeEscapeHtml(str) {
        if (typeof Utils !== 'undefined' && typeof Utils.escapeHtml === 'function') {
            return Utils.escapeHtml(str);
        }
        return String(str ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    },

    // Mở Modal Quét Hóa Đơn
    openModal() {
        const modal = document.getElementById('invoiceScanModal');
        if (!modal) return;
        modal.classList.add('active');
        document.body.classList.add('modal-open');

        // Đồng bộ trạng thái active trên Bottom Nav
        document.querySelectorAll('.mobile-nav-item, .ios-tab-item').forEach(b => b.classList.remove('active'));
        document.getElementById('btnNavInvoiceScan')?.classList.add('active');

        // Nếu chưa có file nào, hiển thị vùng drop zone
        if (!this.currentData) {
            this.showEmptyDropZone();
        }

        // Xin quyền camera/ảnh 1 lần nếu chưa cấp (cấp rồi thì thôi)
        if (!this.hasCameraOrPhotoPermission(false)) {
            this.checkBrowserCameraGrantedAsync().then((granted) => {
                if (!granted) {
                    this._pendingMediaAction = null;
                    document.getElementById('cameraPermissionModal')?.classList.add('active');
                }
            });
        }
    },

    // Đóng Modal Quét Hóa Đơn
    closeModal() {
        const modal = document.getElementById('invoiceScanModal');
        if (!modal) return;
        modal.classList.remove('active');
        document.body.classList.remove('modal-open');

        // Trả active tab về Trang chủ
        document.querySelectorAll('.mobile-nav-item, .ios-tab-item').forEach(b => b.classList.remove('active'));
        document.getElementById('btnNavHome')?.classList.add('active');
    },

    showEmptyDropZone() {
        const dropZone = document.getElementById('invoiceDropZone');
        const splitView = document.getElementById('invoiceSplitView');
        const loadingBox = document.getElementById('invoiceLoadingBox');

        if (dropZone) dropZone.style.display = 'flex';
        if (splitView) splitView.style.display = 'none';
        if (loadingBox) loadingBox.style.display = 'none';
    },

    showLoading(text = 'Đang phân tích hình ảnh & bóc tách hóa đơn bằng AI...') {
        const dropZone = document.getElementById('invoiceDropZone');
        const splitView = document.getElementById('invoiceSplitView');
        const loadingBox = document.getElementById('invoiceLoadingBox');
        const loadingText = document.getElementById('invoiceLoadingText');

        if (dropZone) dropZone.style.display = 'none';
        if (splitView) splitView.style.display = 'none';
        if (loadingBox) loadingBox.style.display = 'flex';
        if (loadingText) loadingText.textContent = text;
        this.isScanning = true;
    },

    hideLoading() {
        const loadingBox = document.getElementById('invoiceLoadingBox');
        if (loadingBox) loadingBox.style.display = 'none';
        this.isScanning = false;
    },

    // Xử lý khi người dùng chọn file từ máy tính / điện thoại
    handleFileInput(input) {
        try {
            window.__pendingMediaPickerReturn = false;
            sessionStorage.removeItem('sothuchi_pending_scan_return');
        } catch (e) {}
        if (!input.files || input.files.length === 0) return;
        const file = input.files[0];
        const scanModal = document.getElementById('invoiceScanModal');
        if (scanModal && !scanModal.classList.contains('active')) {
            this.openModal();
        }
        this.processBlobFile(file, file.name || `invoice_${Date.now()}.jpg`);
        setTimeout(() => { try { input.value = ''; } catch (e) {} }, 0);
    },

    // Xử lý kéo thả (Drag and Drop)
    handleDragOver(e) {
        e.preventDefault();
        e.stopPropagation();
        const dropZone = document.getElementById('invoiceDropZone');
        if (dropZone) dropZone.classList.add('drag-over');
    },

    handleDragLeave(e) {
        e.preventDefault();
        e.stopPropagation();
        const dropZone = document.getElementById('invoiceDropZone');
        if (dropZone) dropZone.classList.remove('drag-over');
    },

    handleDrop(e) {
        e.preventDefault();
        e.stopPropagation();
        const dropZone = document.getElementById('invoiceDropZone');
        if (dropZone) dropZone.classList.remove('drag-over');

        const files = e.dataTransfer?.files;
        if (files && files.length > 0) {
            const file = files[0];
            this.processBlobFile(file, file.name);
        }
    },

    async sanitizeAndOptimizeImage(file) {
        if (!file || !file.type || !file.type.startsWith('image/')) {
            return file;
        }
        try {
            const objUrl = URL.createObjectURL(file);
            try {
                const img = await new Promise((resolve, reject) => {
                    const im = new Image();
                    im.onload = () => resolve(im);
                    im.onerror = reject;
                    im.src = objUrl;
                });
                const maxEdge = 1600;
                const scale = Math.min(1, maxEdge / Math.max(img.width || 1, img.height || 1));
                const canvas = document.createElement('canvas');
                canvas.width = Math.max(1, Math.round((img.width || 1) * scale));
                canvas.height = Math.max(1, Math.round((img.height || 1) * scale));
                const ctx = canvas.getContext('2d');
                ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
                // Vẽ lại lên canvas để xóa toàn bộ EXIF / tọa độ GPS và nén gọn
                const sanitized = await new Promise(r => canvas.toBlob(r, 'image/jpeg', 0.88));
                return sanitized || file;
            } finally {
                URL.revokeObjectURL(objUrl);
            }
        } catch (e) {
            return file;
        }
    },

    async ensureScanPrivacyConsent() {
        if (localStorage.getItem('sothuchi_scan_consent_ack') === 'true') {
            return true;
        }
        if (typeof window.showCustomConfirm !== 'function') {
            localStorage.setItem('sothuchi_scan_consent_ack', 'true');
            return true;
        }
        const res = await window.showCustomConfirm({
            title: 'Xác nhận gửi hóa đơn tới Google Gemini?',
            message: 'Ảnh hóa đơn được tự động xóa metadata EXIF/vị trí trên máy trước khi gửi trực tiếp tới Google Gemini qua API Key của bạn. Trang không lưu giữ ảnh gốc lên máy chủ.',
            okText: 'Đồng ý & Quét',
            okColor: '#2563eb',
            icon: 'fa-solid fa-shield-halved',
            iconBg: '#eff6ff',
            iconColor: '#2563eb'
        });
        if (res && res.confirmed) {
            localStorage.setItem('sothuchi_scan_consent_ack', 'true');
            return true;
        }
        return false;
    },

    // Đọc file Blob và tiến hành quét
    async processBlobFile(file, filename) {
        if (!file) return;
        const scanModal = document.getElementById('invoiceScanModal');
        if (scanModal) {
            scanModal.classList.add('active');
            document.body.classList.add('modal-open');
        }
        this.lastFile = file;
        this.currentRotation = 0;
        this.showLoading(`Đang chuẩn bị ảnh & xóa EXIF: ${filename}...`);

        try {
            const optimizedFile = await this.sanitizeAndOptimizeImage(file);
            this.lastFile = optimizedFile;
            const status = await this.executeScan(optimizedFile, filename, this.currentRotation);
            if (status === 'CANCELLED_CONSENT') {
                this.hideLoading();
                this.showEmptyDropZone();
            }
        } catch (err) {
            this.hideLoading();
            this.showEmptyDropZone();
            const isMissingKey = err && (err.code === 'NO_GEMINI_API_KEY' || String(err.message || '').includes('API Key'));
            if (isMissingKey) {
                if (typeof window.showMissingApiKeyToast === 'function') {
                    window.showMissingApiKeyToast(6500);
                } else if (typeof window.showToast === 'function') {
                    window.showToast('Chưa có API Key', 6500, {
                        actionText: 'Cài ngay',
                        onAction: () => window.openGeminiConfigModal?.()
                    });
                }
            } else if (typeof window.showToast === 'function') {
                window.showToast(`❌ Lỗi quét hóa đơn: ${err.message}`, 4500);
            } else {
                console.error('Lỗi quét hóa đơn:', err.message);
            }
        }
    },

    // Thực hiện quét hóa đơn qua Backend hoặc Client-Side AI
    async executeScan(file, filename, rotation = 0) {
        if (!this.isLocalBackendAvailable() && !this.getGeminiApiKey()) {
            const err = new Error('Chưa có API Key');
            err.code = 'NO_GEMINI_API_KEY';
            throw err;
        }

        const consented = await this.ensureScanPrivacyConsent();
        if (!consented) {
            return 'CANCELLED_CONSENT';
        }

        this.showLoading('Đang phân tích hình ảnh & đối soát số học VND...');

        // 1. Thử gửi lên Python Backend nếu đang chạy localhost/port 5188
        if (this.isLocalBackendAvailable()) {
            try {
                const formData = new FormData();
                formData.append('file', file, filename);
                formData.append('rotation', rotation.toString());

                // Đính kèm API key người dùng nếu đã cấu hình trong trình duyệt
                const savedKey = this.getGeminiApiKey();
                if (savedKey) {
                    formData.append('api_key', savedKey);
                }

                const response = await fetch('/api/scan_invoice', {
                    method: 'POST',
                    body: formData
                });

                if (response.ok) {
                    const resData = await response.json();
                    if (resData.success && resData.data) {
                        this.onScanSuccess(resData.data, file);
                        return;
                    } else {
                        throw new Error(resData.error || 'Server không bóc tách được dữ liệu!');
                    }
                } else {
                    const errJson = await response.json().catch(() => ({}));
                    throw new Error(errJson.error || `HTTP ${response.status}`);
                }
            } catch (serverErr) {
                console.warn('[InvoiceScanner] Backend error or not available:', serverErr.message);
            }
        }

        // 2. Fallback sang Client-Side Gemini Vision API cho Static PWA
        await this.fallbackClientSideScan(file, filename, rotation);
    },

    // Fallback bóc tách trực tiếp trên trình duyệt qua Google Gemini API
    async fallbackClientSideScan(file, filename, rotation = 0) {
        const apiKey = this.getGeminiApiKey();
        if (!apiKey) {
            const err = new Error('Chưa có API Key');
            err.code = 'NO_GEMINI_API_KEY';
            throw err;
        }

        this.showLoading('Đang gửi trực tiếp sang Gemini AI Vision...');

        // Đọc file thành base64
        const base64Data = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });

        const pureBase64 = base64Data.split(',')[1];
        const mimeType = file.type || (filename.toLowerCase().endsWith('.pdf') ? 'application/pdf' : 'image/jpeg');

        const promptText = `
Bạn là chuyên gia bóc tách hóa đơn tiếng Việt chuẩn kế toán.
Hãy trích xuất hình ảnh hóa đơn / bill tính tiền này thành JSON:
{
  "seller_name": "Tên đơn vị bán / Siêu thị / Cửa hàng",
  "seller_tax_code": "Mã số thuế",
  "seller_address": "Địa chỉ",
  "seller_phone": "Số điện thoại",
  "buyer_name": "Tên khách hàng / bên mua",
  "invoice_number": "Số hóa đơn hoặc mã phiếu",
  "invoice_date": "DD/MM/YYYY",
  "items": [
    {
      "item_no": 1,
      "item_name": "Tên món hàng / sản phẩm",
      "unit": "ĐVT",
      "quantity": 1.0,
      "unit_price": 50000.0,
      "discount": 0.0,
      "amount": 50000.0,
      "vat_rate": 8.0,
      "vat_amount": 4000.0,
      "total_line_amount": 54000.0
    }
  ],
  "subtotal": 50000.0,
  "discount": 0.0,
  "vat_total": 4000.0,
  "total_payment": 54000.0
}
QUY TẮC BẮT BUỘC: Tiền Việt Nam (VND) không có xu lẻ, các số "50.000" phải là 50000. Chỉ trả về JSON nguyên bản, không dùng markdown.`;

        const requestBody = {
            contents: [
                {
                    parts: [
                        { text: promptText },
                        {
                            inline_data: {
                                mime_type: mimeType,
                                data: pureBase64
                            }
                        }
                    ]
                }
            ],
            generationConfig: {
                temperature: 0.1,
                response_mime_type: "application/json"
            }
        };

        let resData;
        if (typeof window.callGeminiGenerateContent === 'function') {
            resData = await window.callGeminiGenerateContent(apiKey, requestBody);
        } else {
            const fallbackModels = ['gemini-3.5-flash-lite', 'gemini-3.6-flash', 'gemini-3.8-flash', 'gemini-3.1-flash-lite', 'gemini-flash-latest'];
            let lastErr = null;
            for (const mdl of fallbackModels) {
                const apiUrl = `https://generativelanguage.googleapis.com/v1beta/models/${mdl}:generateContent?key=${encodeURIComponent(apiKey)}`;
                const response = await fetch(apiUrl, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(requestBody)
                });
                if (response.ok) {
                    resData = await response.json();
                    break;
                }
                const errBody = await response.json().catch(() => ({}));
                lastErr = new Error(errBody.error?.message || `Lỗi Gemini API: HTTP ${response.status}`);
            }
            if (!resData) throw lastErr || new Error('Không thể kết nối Gemini API');
        }

        const rawJsonText = resData.candidates?.[0]?.content?.parts?.[0]?.text || '{}';
        const cleanedJson = rawJsonText.replace(/^```json\s*/i, '').replace(/^```\s*/, '').replace(/```$/, '').trim();
        const parsed = JSON.parse(cleanedJson);

        // Chuẩn hóa và render
        parsed.images = [{ page: 1, thumbnail: base64Data }];
        parsed.total_pages = 1;

        this.onScanSuccess(parsed, file);
    },

    // Khi quét thành công: Nạp dữ liệu và mở Split-View
    onScanSuccess(data, file) {
        this.hideLoading();
        this.currentData = data;
        this.currentImages = data.images || [];
        this.currentPageIdx = 0;
        this.zoomScale = 1.0;
        this.panX = 0;
        this.panY = 0;

        // Tự động phân loại danh mục nếu chưa có
        const seller = data.seller_name || '';
        const suggestedCat = this.detectCategory(seller, data.items);
        this.currentData.suggested_category_id = data.suggested_category_id || suggestedCat.id;
        this.currentData.suggested_category_name = data.suggested_category_name || suggestedCat.name;

        // Hiển thị Split View
        const dropZone = document.getElementById('invoiceDropZone');
        const splitView = document.getElementById('invoiceSplitView');
        if (dropZone) dropZone.style.display = 'none';
        if (splitView) splitView.style.display = 'grid';

        // Render hai cột
        this.renderImageViewer();
        this.renderInvoiceDataTable();

        if (typeof showToast === 'function') {
            showToast(`✅ Đã quét xong: ${data.items?.length || 0} món • Tổng: ${Utils.formatCurrency(data.total_payment || 0)}`);
        }
    },

    // Phân loại danh mục tự động trên Client (khớp 100% ID của AppData)
    detectCategory(sellerName, items = []) {
        const fullStr = (sellerName + ' ' + (items.map(i => i.item_name || i.name).join(' '))).toLowerCase();

        if (fullStr.includes('xăng') || fullStr.includes('petrolimex') || fullStr.includes('pvoil') || fullStr.includes('vé xe') || fullStr.includes('grab') || fullStr.includes('taxi')) {
            return { id: 'cat_transport', name: 'Đi lại & Xăng xe' };
        }
        if (fullStr.includes('thuốc') || fullStr.includes('long châu') || fullStr.includes('pharmacity') || fullStr.includes('bệnh viện') || fullStr.includes('khám')) {
            return { id: 'cat_health', name: 'Sức khỏe & Y tế' };
        }
        if (fullStr.includes('điện') || fullStr.includes('nước') || fullStr.includes('internet') || fullStr.includes('viettel') || fullStr.includes('vnpt')) {
            return { id: 'cat_bills', name: 'Hóa đơn & Nhà cửa' };
        }
        if (fullStr.includes('cơm') || fullStr.includes('bún') || fullStr.includes('phở') || fullStr.includes('cà phê') || fullStr.includes('cafe') || fullStr.includes('trà sữa') || fullStr.includes('nhà hàng') || fullStr.includes('ăn')) {
            return { id: 'cat_food', name: 'Ăn uống & Đi chợ' };
        }
        if (fullStr.includes('siêu thị') || fullStr.includes('winmart') || fullStr.includes('co.opmart') || fullStr.includes('bách hóa xanh') || fullStr.includes('mua sắm') || fullStr.includes('shopee')) {
            return { id: 'cat_shopping', name: 'Mua sắm & Đồ dùng' };
        }
        return { id: 'cat_unclassified_expense', name: 'Chưa phân loại' };
    },

    // =========================================================================
    // CỘT TRÁI: IMAGE VIEWER (ZOOM, PAN, ROTATE, MULTI-PAGE)
    // =========================================================================
    renderImageViewer() {
        const imgEl = document.getElementById('scanPreviewImg');
        const pageRatioLbl = document.getElementById('lblScanPageRatio');
        const zoomLbl = document.getElementById('lblScanZoomPercent');

        if (!imgEl) return;

        if (this.currentImages.length > 0) {
            const pageData = this.currentImages[this.currentPageIdx] || this.currentImages[0];
            imgEl.src = pageData.thumbnail || '';
            imgEl.style.display = 'block';
        } else {
            imgEl.style.display = 'none';
        }

        if (pageRatioLbl) {
            pageRatioLbl.textContent = `${this.currentPageIdx + 1} / ${Math.max(1, this.currentImages.length)}`;
        }
        if (zoomLbl) {
            zoomLbl.textContent = `${Math.round(this.zoomScale * 100)}%`;
        }

        this.applyImageTransform();
    },

    applyImageTransform() {
        const wrapper = document.getElementById('scanImageWrapper');
        if (!wrapper) return;
        wrapper.style.transform = `translate(${this.panX}px, ${this.panY}px) scale(${this.zoomScale}) rotate(${this.currentRotation}deg)`;
    },

    zoomImage(delta) {
        this.zoomScale = Math.max(0.4, Math.min(4.0, this.zoomScale + delta));
        const zoomLbl = document.getElementById('lblScanZoomPercent');
        if (zoomLbl) zoomLbl.textContent = `${Math.round(this.zoomScale * 100)}%`;
        this.applyImageTransform();
    },

    resetZoom() {
        this.zoomScale = 1.0;
        this.panX = 0;
        this.panY = 0;
        const zoomLbl = document.getElementById('lblScanZoomPercent');
        if (zoomLbl) zoomLbl.textContent = '100%';
        this.applyImageTransform();
    },

    rotateImage(deg = 90) {
        this.currentRotation = (this.currentRotation + deg) % 360;
        this.applyImageTransform();
    },

    // Quét lại ảnh với góc xoay mới
    rescanWithRotation() {
        if (!this.lastFile) return;
        this.processBlobFile(this.lastFile, this.lastFile.name || 'invoice.jpg');
    },

    prevPage() {
        if (this.currentPageIdx > 0) {
            this.currentPageIdx--;
            this.renderImageViewer();
        }
    },

    nextPage() {
        if (this.currentPageIdx < this.currentImages.length - 1) {
            this.currentPageIdx++;
            this.renderImageViewer();
        }
    },

    // Sự kiện lăn chuột để Zoom
    handleWheel(e) {
        e.preventDefault();
        const delta = e.deltaY < 0 ? 0.15 : -0.15;
        this.zoomImage(delta);
    },

    // Sự kiện kéo chuột để Pan
    handleMouseDown(e) {
        if (e.target.closest('button')) return;
        this.isDragging = true;
        this.dragStartX = e.clientX - this.panX;
        this.dragStartY = e.clientY - this.panY;
        const stage = document.getElementById('scanImageStage');
        if (stage) stage.style.cursor = 'grabbing';
    },

    handleMouseMove(e) {
        if (!this.isDragging) return;
        this.panX = e.clientX - this.dragStartX;
        this.panY = e.clientY - this.dragStartY;
        this.applyImageTransform();
    },

    handleMouseUp() {
        this.isDragging = false;
        const stage = document.getElementById('scanImageStage');
        if (stage) stage.style.cursor = 'grab';
    },

    // =========================================================================
    // CỘT PHẢI: BẢNG DỮ LIỆU HÓA ĐƠN & DANH MỤC
    // =========================================================================
    renderInvoiceDataTable() {
        if (!this.currentData) return;

        // Điền Metadata
        const inpSeller = document.getElementById('invSellerName');
        const inpDate = document.getElementById('invDate');
        const inpNumber = document.getElementById('invNumber');
        const inpTax = document.getElementById('invTaxCode');
        const selCategory = document.getElementById('invCategorySelect');

        if (inpSeller) inpSeller.value = this.currentData.seller_name || '';
        if (inpDate) inpDate.value = this.formatDateForInput(this.currentData.invoice_date);
        if (inpNumber) inpNumber.value = this.currentData.invoice_number || '';
        if (inpTax) inpTax.value = this.currentData.seller_tax_code || '';

        // Nạp danh sách danh mục chi tiêu vào dropdown
        if (selCategory) {
            const categories = (typeof AppData !== 'undefined' && typeof AppData.getCategoriesByType === 'function')
                ? AppData.getCategoriesByType('expense')
                : [];
            selCategory.innerHTML = categories.map(c => `
                <option value="${c.id}" ${c.id === this.currentData.suggested_category_id ? 'selected' : ''}>
                    ${c.emoji ? c.emoji + ' ' : ''}${this.safeEscapeHtml(c.name)}
                </option>
            `).join('');
        }

        // Render các dòng mặt hàng
        this.renderTableItems();
        this.updateFinancialSummary();
    },

    formatDateForInput(dateStr) {
        if (!dateStr) return (typeof Utils !== 'undefined' && Utils.getLocalDateString) ? Utils.getLocalDateString(new Date()) : new Date().toISOString().split('T')[0];
        // Nếu là DD/MM/YYYY
        const parts = dateStr.split('/');
        if (parts.length === 3) {
            return `${parts[2]}-${parts[1].padStart(2, '0')}-${parts[0].padStart(2, '0')}`;
        }
        return dateStr;
    },

    renderTableItems() {
        const tbody = document.getElementById('invItemsTableBody');
        if (!tbody) return;

        const items = this.currentData.items || [];
        if (items.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding: 20px; color: #94a3b8;">Không có mặt hàng nào. Bấm "+ Thêm Món" để bổ sung.</td></tr>`;
            return;
        }

        tbody.innerHTML = items.map((it, idx) => `
            <tr data-index="${idx}">
                <td style="text-align: center; width: 36px; color: #64748b; font-weight: 600;">${idx + 1}</td>
                <td>
                    <input type="text" class="inv-table-input item-name-field" value="${this.safeEscapeHtml(it.item_name || it.name || '')}" onchange="InvoiceScanner.updateItemField(${idx}, 'item_name', this.value)">
                </td>
                <td style="width: 60px;">
                    <input type="text" class="inv-table-input text-center" value="${this.safeEscapeHtml(it.unit || '')}" onchange="InvoiceScanner.updateItemField(${idx}, 'unit', this.value)">
                </td>
                <td style="width: 55px;">
                    <input type="number" step="any" class="inv-table-input text-right" value="${it.quantity || 1}" onchange="InvoiceScanner.updateItemField(${idx}, 'quantity', this.value)">
                </td>
                <td style="width: 95px;">
                    <input type="text" class="inv-table-input text-right" value="${Utils.formatCurrency(it.unit_price || 0)}" onchange="InvoiceScanner.updateItemPrice(${idx}, this.value)">
                </td>
                <td style="width: 105px; text-align: right; font-weight: 700; color: #0f172a;">
                    <span class="item-amount-label">${Utils.formatCurrency(it.total_line_amount || it.amount || 0)}</span>
                </td>
                <td style="text-align: center; width: 40px;">
                    <button type="button" class="btn-del-inv-row" onclick="InvoiceScanner.deleteItemRow(${idx})" title="Xóa dòng">
                        <i class="fa-solid fa-xmark"></i>
                    </button>
                </td>
            </tr>
        `).join('');
    },

    updateItemField(idx, field, value) {
        if (!this.currentData || !this.currentData.items[idx]) return;
        const it = this.currentData.items[idx];

        if (field === 'quantity') {
            it.quantity = parseFloat(value) || 1;
            it.amount = Math.round(it.quantity * (it.unit_price || 0));
            it.total_line_amount = it.amount + (it.vat_amount || 0);
        } else {
            it[field] = value;
        }

        this.renderTableItems();
        this.recalculateTotal();
    },

    updateItemPrice(idx, valueStr) {
        if (!this.currentData || !this.currentData.items[idx]) return;
        const it = this.currentData.items[idx];
        const num = Utils.parseInputAmount(valueStr);
        it.unit_price = num;
        it.amount = Math.round((it.quantity || 1) * it.unit_price);
        it.total_line_amount = it.amount + (it.vat_amount || 0);

        this.renderTableItems();
        this.recalculateTotal();
    },

    deleteItemRow(idx) {
        if (!this.currentData || !this.currentData.items) return;
        this.currentData.items.splice(idx, 1);
        this.renderTableItems();
        this.recalculateTotal();
    },

    addItemRow() {
        if (!this.currentData) return;
        if (!this.currentData.items) this.currentData.items = [];
        this.currentData.items.push({
            item_no: this.currentData.items.length + 1,
            item_name: 'Mặt hàng mới',
            unit: 'Cái',
            quantity: 1,
            unit_price: 0,
            amount: 0,
            total_line_amount: 0
        });
        this.renderTableItems();
    },

    recalculateTotal() {
        if (!this.currentData || !this.currentData.items) return;
        const subtotal = this.currentData.items.reduce((s, it) => s + (Number(it.amount) || 0), 0);
        const vatTotal = this.currentData.items.reduce((s, it) => s + (Number(it.vat_amount) || 0), 0);
        const discount = Number(this.currentData.discount) || 0;
        const total = Math.max(0, subtotal - discount + vatTotal);

        this.currentData.subtotal = subtotal;
        this.currentData.vat_total = vatTotal;
        this.currentData.total_payment = total;

        this.updateFinancialSummary();
    },

    updateFinancialSummary() {
        if (!this.currentData) return;
        const elSubtotal = document.getElementById('lblInvSubtotal');
        const elVat = document.getElementById('lblInvVat');
        const elDiscount = document.getElementById('lblInvDiscount');
        const elTotal = document.getElementById('lblInvTotalPayment');
        const elItemCount = document.getElementById('lblInvItemCount');

        if (elSubtotal) elSubtotal.textContent = Utils.formatCurrency(this.currentData.subtotal || 0);
        if (elVat) elVat.textContent = Utils.formatCurrency(this.currentData.vat_total || 0);
        if (elDiscount) elDiscount.textContent = Utils.formatCurrency(this.currentData.discount || 0);
        if (elTotal) elTotal.textContent = Utils.formatCurrency(this.currentData.total_payment || 0);
        if (elItemCount) elItemCount.textContent = `${this.currentData.items?.length || 0} món`;
    },

    // =========================================================================
    // HÀNH ĐỘNG: LƯU VÀO SỔ THU CHI & XUẤT EXCEL
    // =========================================================================

    // Lưu thành 1 giao dịch tổng trong Sổ Thu Chi kèm toàn bộ món con (sub_items)
    async saveToSmartFinance() {
        if (!this.currentData) return;

        const seller = (document.getElementById('invSellerName')?.value || this.currentData.seller_name || '').trim();
        const invDateInput = document.getElementById('invDate')?.value;
        const invNumber = (document.getElementById('invNumber')?.value || this.currentData.invoice_number || '').trim();
        const categoryId = document.getElementById('invCategorySelect')?.value || this.currentData.suggested_category_id || 'cat_shopping';

        const totalPayment = Number(this.currentData.total_payment) || 0;
        if (totalPayment <= 0) {
            if (typeof window.showToast === 'function') window.showToast('⚠️ Tổng tiền thanh toán phải lớn hơn 0!');
            return;
        }

        // Chuyển ngày sang ISO string
        let txDate = new Date().toISOString();
        if (invDateInput) {
            const d = new Date(invDateInput + 'T12:00:00');
            if (!isNaN(d.getTime())) {
                txDate = d.toISOString();
            }
        }

        // Chuẩn hóa tên ghi chú
        let note = seller ? `Hóa đơn ${seller}` : 'Hóa đơn mua sắm';
        if (invNumber && invNumber !== '---') {
            note += ` (#${invNumber})`;
        }

        // Chuẩn hóa mảng món con sub_items
        const sub_items = (this.currentData.items || []).map(it => ({
            name: it.item_name || it.name || 'Mặt hàng',
            quantity: Number(it.quantity) || 1,
            unit_price: Number(it.unit_price) || 0,
            amount: Number(it.total_line_amount || it.amount) || 0,
            unit: it.unit || '',
            categoryId: it.category_id || categoryId
        }));

        const newTx = {
            type: 'expense',
            amount: totalPayment,
            categoryId: categoryId,
            category_id: categoryId,
            note: note,
            date: txDate,
            sub_items: sub_items
        };

        const btnSave = document.getElementById('btnSaveInvoiceToApp');
        if (btnSave) btnSave.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang lưu...';

        try {
            if (typeof window.saveTransactionUniversal === 'function') {
                await window.saveTransactionUniversal(newTx);
            } else {
                AppData.addTransaction(newTx);
                if (typeof window.refreshAppView === 'function') await window.refreshAppView();
                else if (typeof window.renderAppUI === 'function') window.renderAppUI();
            }

            if (typeof window.showToast === 'function') {
                window.showToast(`🎉 Đã lưu hóa đơn vào Sổ: -${Utils.formatCurrency(totalPayment)} (${sub_items.length} món)`, 3500);
            }

            this.closeModal();
        } catch (err) {
            if (typeof window.showToast === 'function') window.showToast(`❌ Lỗi khi lưu giao dịch: ${err.message}`, 4500);
        } finally {
            if (btnSave) btnSave.innerHTML = '<i class="fa-solid fa-floppy-disk"></i> Lưu Vào Sổ Thu Chi';
        }
    },

    // Tùy chọn: Tách từng mặt hàng thành các giao dịch riêng biệt
    async saveAsSeparateTransactions() {
        if (!this.currentData || !this.currentData.items || this.currentData.items.length === 0) {
            if (typeof window.showToast === 'function') window.showToast('⚠️ Không có mặt hàng nào để tách!');
            return;
        }

        const count = this.currentData.items.length;
        if (typeof window.showCustomConfirm === 'function') {
            const res = await window.showCustomConfirm({
                title: 'Tách Thành Nhiều Khoản Chi?',
                message: `Bạn có chắc muốn tách ${count} món hàng này thành ${count} khoản chi riêng biệt trong Sổ không?`,
                okText: 'Tách Ngay',
                okColor: '#2563eb',
                icon: 'fa-solid fa-arrows-split-up-and-left',
                iconBg: '#eff6ff',
                iconColor: '#2563eb'
            });
            if (!res || !res.confirmed) return;
        }

        const seller = (document.getElementById('invSellerName')?.value || this.currentData.seller_name || '').trim();
        const invDateInput = document.getElementById('invDate')?.value;
        const mainCatId = document.getElementById('invCategorySelect')?.value || 'cat_shopping';

        let txDate = new Date().toISOString();
        if (invDateInput) {
            const d = new Date(invDateInput + 'T12:00:00');
            if (!isNaN(d.getTime())) {
                txDate = d.toISOString();
            }
        }

        const batchList = this.currentData.items.map(it => ({
            type: 'expense',
            amount: Number(it.total_line_amount || it.amount) || 0,
            categoryId: it.category_id || mainCatId,
            note: `${it.item_name || 'Món'} (${seller || 'Hóa đơn'})`,
            date: txDate,
            sub_items: []
        })).filter(t => t.amount > 0);

        try {
            if (typeof window.saveTransactionUniversal === 'function') {
                for (const itemTx of batchList) {
                    await window.saveTransactionUniversal({ ...itemTx, category_id: itemTx.categoryId });
                }
            } else {
                AppData.addBatchTransactions(batchList);
                if (typeof window.refreshAppView === 'function') await window.refreshAppView();
                else if (typeof window.renderAppUI === 'function') window.renderAppUI();
            }
            if (typeof window.showToast === 'function') {
                window.showToast(`✅ Đã tách thành ${batchList.length} khoản chi riêng biệt!`);
            }
            this.closeModal();
        } catch (err) {
            if (typeof window.showToast === 'function') window.showToast(`❌ Lỗi khi lưu: ${err.message}`, 4500);
        }
    },

    // Xuất file Excel (.xlsx) chuẩn kế toán
    async exportToExcel() {
        if (!this.currentData) return;

        if (this.isLocalBackendAvailable()) {
            try {
                // Thử gọi qua Python backend trước
                const response = await fetch('/api/export_invoice_excel', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(this.currentData)
                });

                if (response.ok) {
                    const blob = await response.blob();
                    const url = window.URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    const invNum = this.currentData.invoice_number || 'Bill';
                    a.download = `HoaDon_${invNum}_${Date.now()}.xlsx`;
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                    window.URL.revokeObjectURL(url);
                    if (typeof showToast === 'function') showToast('📥 Đã tải file Excel hóa đơn thành công!');
                    return;
                }
            } catch (e) {
                console.warn('[InvoiceScanner] Backend export failed, fallback local ExcelJS...');
            }
        }

        // Fallback dùng ExcelJS cục bộ nếu không có backend
        if (typeof ExcelJS !== 'undefined') {
            const wb = new ExcelJS.Workbook();
            const ws = wb.addWorksheet('Chi Tiết Hóa Đơn');

            ws.columns = [
                { header: 'STT', key: 'stt', width: 8 },
                { header: 'Tên Hàng Hóa', key: 'name', width: 35 },
                { header: 'ĐVT', key: 'unit', width: 10 },
                { header: 'Số Lượng', key: 'qty', width: 12 },
                { header: 'Đơn Giá', key: 'price', width: 18 },
                { header: 'Thành Tiền', key: 'amount', width: 20 }
            ];

            (this.currentData.items || []).forEach((it, i) => {
                ws.addRow({
                    stt: i + 1,
                    name: it.item_name || '',
                    unit: it.unit || '',
                    qty: it.quantity || 1,
                    price: it.unit_price || 0,
                    amount: it.total_line_amount || it.amount || 0
                });
            });

            const buf = await wb.xlsx.writeBuffer();
            const blob = new Blob([buf], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `HoaDon_${Date.now()}.xlsx`;
            a.click();
            if (typeof showToast === 'function') showToast('📥 Đã xuất file Excel hóa đơn!');
        }
    },

    // Quét bill nhanh ngay trong form thêm giao dịch (txModal)
    triggerQuickScanForTxModal() {
        if (!this.hasCameraOrPhotoPermission(false)) {
            this.checkBrowserCameraGrantedAsync().then((granted) => {
                if (granted) {
                    this._runQuickScanFilePicker();
                } else {
                    this._pendingMediaAction = () => this._runQuickScanFilePicker();
                    document.getElementById('cameraPermissionModal')?.classList.add('active');
                }
            });
            return;
        }
        this._runQuickScanFilePicker();
    },

    _runQuickScanFilePicker() {
        const fileInput = document.createElement('input');
        fileInput.type = 'file';
        fileInput.accept = 'image/*,application/pdf';
        fileInput.onchange = async (e) => {
            const file = e.target.files?.[0];
            if (!file) return;

            if (typeof showToast === 'function') {
                showToast('⏳ Đang nhận diện hóa đơn bill bằng AI...', 4000);
            }

            try {
                let scanResult = null;
                if (this.isLocalBackendAvailable()) {
                    const formData = new FormData();
                    formData.append('file', file);
                    const savedKey = this.getGeminiApiKey();
                    if (savedKey) formData.append('api_key', savedKey);

                    const response = await fetch('/api/scan_invoice', { method: 'POST', body: formData }).catch(() => null);
                    if (response && response.ok) {
                        const resJson = await response.json();
                        scanResult = resJson.data;
                    }
                }

                if (!scanResult) {
                    // Mở modal đầy đủ để người dùng quét trực quan
                    this.openModal();
                    this.processBlobFile(file, file.name);
                    return;
                }

                // Điền tự động vào txModal
                const txAmount = document.getElementById('txAmount');
                const txNote = document.getElementById('txNote');
                const txCategory = document.getElementById('txCategory');
                const txType = document.getElementById('txType');

                if (txType) txType.value = 'expense';
                if (typeof window.setModalType === 'function') window.setModalType('expense', scanResult.suggested_category_id || null);
                else if (typeof window.handleSelectModalType === 'function') window.handleSelectModalType('expense');

                if (txAmount && scanResult.total_payment) {
                    txAmount.value = Number(scanResult.total_payment).toLocaleString('vi-VN');
                }

                if (txNote) {
                    const seller = scanResult.seller_name || 'Hóa đơn mua sắm';
                    txNote.value = `[HĐ] ${seller}`;
                }

                if (txCategory && scanResult.suggested_category_id) {
                    txCategory.value = scanResult.suggested_category_id;
                }

                // Nạp vào món con sub_items của txModal qua helper expose từ app.js
                if (scanResult.items && scanResult.items.length > 0) {
                    const convertedSub = scanResult.items.map(it => ({
                        name: it.item_name || 'Món',
                        amount: Number(it.total_line_amount || it.amount) || 0,
                        categoryId: it.category_id || scanResult.suggested_category_id || 'cat_food'
                    }));
                    if (typeof window.applySubItemsToModal === 'function') {
                        window.applySubItemsToModal(convertedSub);
                    }
                }

                if (typeof window.showToast === 'function') {
                    window.showToast(`✨ Đã nạp thông tin bill: ${scanResult.items?.length || 0} món vào giao dịch!`);
                }
            } catch (err) {
                if (typeof window.showToast === 'function') {
                    window.showToast(`⚠️ Quét nhanh chưa khả dụng (${err.message}). Đang mở khung quét chi tiết...`, 4000);
                }
                this.openModal();
                this.processBlobFile(file, file.name);
            }
        };
        fileInput.click();
    }
};

// Khởi chạy khi DOM sẵn sàng
document.addEventListener('DOMContentLoaded', () => {
    InvoiceScanner.init();
});
