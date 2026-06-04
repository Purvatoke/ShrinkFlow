/**
 * ShrinkFlow - Core Frontend Controller
 * Handles drag-and-drop events, metadata queries, and triggers compression requests.
 */

document.addEventListener('DOMContentLoaded', () => {
    // API Endpoint URL (Toggles dynamically between local server and web-hosted domain)
    const isLocal = !window.location.origin || 
                    window.location.origin.includes('file://') || 
                    window.location.origin === 'null' || 
                    window.location.protocol === 'file:';
    const API_URL = isLocal ? 'http://127.0.0.1:5000' : 'https://purva.pythonanywhere.com';

    // Hooking DOM Elements
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    const infoContainer = document.getElementById('info-container');
    const actionBtnContainer = document.getElementById('action-btn-container');
    const compressBtn = document.getElementById('compress-btn');
    const customizeBtn = document.getElementById('customize-btn');
    const btnSpinner = document.getElementById('btn-spinner');
    const btnText = document.getElementById('btn-text');
    const customBtnText = document.getElementById('custom-btn-text');
    const btnArrowIcon = document.getElementById('btn-arrow-icon');
    const removeFileBtn = document.getElementById('remove-file-btn');

    // Hooking Info Panels
    const infoBadge = document.getElementById('info-badge');
    const infoName = document.getElementById('info-name');
    const infoSize = document.getElementById('info-size');
    const infoType = document.getElementById('info-type');

    // Hooking Dynamic Meta Fields
    const meta1Container = document.getElementById('meta-item-1-container');
    const metaLabel1 = document.getElementById('meta-label-1');
    const metaVal1 = document.getElementById('meta-val-1');
    
    const meta2Container = document.getElementById('meta-item-2-container');
    const metaLabel2 = document.getElementById('meta-label-2');
    const metaVal2 = document.getElementById('meta-val-2');

    // Hooking Compressed Size Fields
    const compressedSizeContainer = document.getElementById('compressed-size-container');
    const infoCompressedSize = document.getElementById('info-compressed-size');

    // Hooking Custom Option Elements
    const customOptionsContainer = document.getElementById('custom-options-container');
    const optImageGroup = document.getElementById('opt-image-group');
    const optPdfGroup = document.getElementById('opt-pdf-group');
    const optVideoGroup = document.getElementById('opt-video-group');

    // Hooking Sliders and Slider Indicators
    const optImageQuality = document.getElementById('opt-image-quality');
    const valImageQuality = document.getElementById('val-image-quality');
    optImageQuality.addEventListener('input', () => {
        valImageQuality.textContent = optImageQuality.value;
    });

    const optImageDim = document.getElementById('opt-image-dim');
    const valImageDim = document.getElementById('val-image-dim');
    optImageDim.addEventListener('input', () => {
        valImageDim.textContent = optImageDim.value;
    });

    // Variable to track the active file selected
    let selectedFile = null;

    // ==========================================
    // DRAG AND DROP HANDLERS
    // ==========================================

    // Prevent default drag behaviors on the window
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        window.addEventListener(eventName, preventDefaults, false);
    });

    // Add dragover visual cue classes
    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.add('dragover'), false);
    });

    // Remove dragover classes when dragging leaves
    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.remove('dragover'), false);
    });

    // File dropped handler
    dropZone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            handleFileSelection(files[0]);
        }
    }, false);

    // Click on dropzone triggers system file-picker
    dropZone.addEventListener('click', (e) => {
        // Prevent click trigger if the user clicked inside the metadata/action/options panel inside the card
        if (e.target.closest('#info-container') || e.target.closest('#action-btn-container') || e.target.closest('#custom-options-container')) {
            return;
        }
        fileInput.click();
    });

    // File input selection event
    fileInput.addEventListener('change', () => {
        if (fileInput.files.length > 0) {
            handleFileSelection(fileInput.files[0]);
        }
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    // ==========================================
    // METADATA PARSING & DISPLAY
    // ==========================================

    /**
     * Formats bytes into a human-readable file size.
     */
    function formatBytes(bytes, decimals = 2) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const dm = decimals < 0 ? 0 : decimals;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
    }

    /**
     * Handles the file once it is received from drop or picker.
     */
    function handleFileSelection(file) {
        selectedFile = file;

        // Reset visual fields
        meta1Container.style.display = 'none';
        meta2Container.style.display = 'none';
        compressedSizeContainer.style.display = 'none';

        // Prepopulate basic client-side metrics instantly
        const lastDot = file.name.lastIndexOf('.');
        const ext = lastDot !== -1 ? file.name.substring(lastDot).toUpperCase() : 'FILE';
        infoBadge.textContent = ext.replace('.', '') || 'FILE';
        infoName.textContent = file.name;
        infoSize.textContent = formatBytes(file.size);
        infoType.textContent = file.type || 'application/octet-stream';

        // Setup options panel options based on file type
        const extLower = ext.toLowerCase();
        
        optImageGroup.style.display = 'none';
        optPdfGroup.style.display = 'none';
        optVideoGroup.style.display = 'none';
        
        if (['.jpg', '.jpeg', '.png', '.gif', '.webp', '.pptx', '.ppt', '.zip'].includes(extLower)) {
            optImageGroup.style.display = 'flex';
        } else if (extLower === '.pdf') {
            optPdfGroup.style.display = 'flex';
        } else if (['.mp4', '.avi', '.mov', '.mkv'].includes(extLower)) {
            optVideoGroup.style.display = 'flex';
        }

        // Animate container displays
        infoContainer.style.display = 'block';
        actionBtnContainer.style.display = 'block';

        // Reset buttons to standard state initially
        customOptionsContainer.style.display = 'none';
        customizeBtn.classList.remove('active');
        btnText.textContent = 'Standard Compress';
        customBtnText.textContent = 'Customize Options';

        // Query backend `/file-info` for advanced metadata properties
        fetchAdvancedMetadata(file);
    }

    /**
     * Calls the backend to retrieve deep metadata (dimensions, pages, fps).
     */
    function fetchAdvancedMetadata(file) {
        const formData = new FormData();
        formData.append('file', file);

        fetch(`${API_URL}/file-info`, {
            method: 'POST',
            body: formData
        })
        .then(response => {
            if (!response.ok) throw new Error('Failed to query info');
            return response.json();
        })
        .then(data => {
            if (data.meta) {
                let keys = Object.keys(data.meta);
                if (keys.length > 0) {
                    const key1 = keys[0];
                    metaLabel1.textContent = formatMetaKeyName(key1);
                    metaVal1.textContent = data.meta[key1];
                    meta1Container.style.display = 'flex';
                    
                    if (keys.length > 1) {
                        const key2 = keys[1];
                        metaLabel2.textContent = formatMetaKeyName(key2);
                        metaVal2.textContent = data.meta[key2];
                        meta2Container.style.display = 'flex';
                    }
                }
            }
        })
        .catch(err => {
            console.log('Backend metadata service unavailable or error occurred:', err.message);
        });
    }

    function formatMetaKeyName(key) {
        if (key === 'fps') return 'FPS';
        return key.charAt(0).toUpperCase() + key.slice(1);
    }

    // ==========================================
    // CUSTOM OPTION PANEL TOGGLER
    // ==========================================

    customizeBtn.addEventListener('click', () => {
        if (!selectedFile) return;

        const isOpen = customOptionsContainer.style.display === 'block';
        if (isOpen) {
            customOptionsContainer.style.display = 'none';
            customizeBtn.classList.remove('active');
            btnText.textContent = 'Standard Compress';
            customBtnText.textContent = 'Customize Options';
        } else {
            customOptionsContainer.style.display = 'block';
            customizeBtn.classList.add('active');
            btnText.textContent = 'Apply & Compress';
            customBtnText.textContent = 'Hide Options';
        }
    });

    // ==========================================
    // COMPRESSION INITIATION
    // ==========================================

    compressBtn.addEventListener('click', () => {
        if (!selectedFile) return;

        // Visual loading transition state
        compressBtn.disabled = true;
        customizeBtn.disabled = true;
        btnSpinner.style.display = 'inline-block';
        btnArrowIcon.style.display = 'none';
        btnText.textContent = 'Optimizing...';
        dropZone.style.pointerEvents = 'none';
        removeFileBtn.style.pointerEvents = 'none';

        const isCustomMode = customizeBtn.classList.contains('active');
        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('compress_mode', isCustomMode ? 'custom' : 'standard');

        if (isCustomMode) {
            const lastDot = selectedFile.name.lastIndexOf('.');
            const extLower = lastDot !== -1 ? selectedFile.name.substring(lastDot).toLowerCase() : '';
            
            if (['.jpg', '.jpeg', '.png', '.gif', '.webp', '.pptx', '.ppt', '.zip'].includes(extLower)) {
                formData.append('image_quality', optImageQuality.value);
                formData.append('image_max_dim', optImageDim.value);
            } else if (extLower === '.pdf') {
                formData.append('pdf_quality', document.getElementById('opt-pdf-quality').value);
            } else if (['.mp4', '.avi', '.mov', '.mkv'].includes(extLower)) {
                formData.append('video_res', document.getElementById('opt-video-res').value);
                formData.append('video_bitrate', document.getElementById('opt-video-bitrate').value);
            }
        }

        fetch(`${API_URL}/compress`, {
            method: 'POST',
            body: formData
        })
        .then(async response => {
            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.error || 'Server error during compression');
            }
            return response.blob();
        })
        .then(blob => {
            // Update UI with compressed size
            const compSizeFormatted = formatBytes(blob.size);
            const savingsPercent = ((selectedFile.size - blob.size) / selectedFile.size * 100).toFixed(1);
            infoCompressedSize.textContent = `${compSizeFormatted} (${savingsPercent}% saved)`;
            compressedSizeContainer.style.display = 'flex';

            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            
            const originalName = selectedFile.name;
            const lastDotIndex = originalName.lastIndexOf('.');
            const baseName = lastDotIndex !== -1 ? originalName.substring(0, lastDotIndex) : originalName;
            const fileExt = lastDotIndex !== -1 ? originalName.substring(lastDotIndex) : '';
            
            // DOWNLOAD FILE DIRECTLY IN ITS NATIVE FORM
            a.download = `${baseName}_compressed${fileExt}`;
            document.body.appendChild(a);
            a.click();
            
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url);
        })
        .catch(err => {
            alert(`Compression Error: ${err.message}`);
            console.error('Compression pipeline failed:', err);
        })
        .finally(() => {
            // Revert loading transitions back to idle
            compressBtn.disabled = false;
            customizeBtn.disabled = false;
            btnSpinner.style.display = 'none';
            btnArrowIcon.style.display = 'inline-block';
            btnText.textContent = isCustomMode ? 'Apply & Compress' : 'Standard Compress';
            dropZone.style.pointerEvents = 'auto';
            removeFileBtn.style.pointerEvents = 'auto';
        });
    });

    // ==========================================
    // FILE RESET HANDLERS
    // ==========================================

    removeFileBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        resetDashboard();
    });

    function resetDashboard() {
        selectedFile = null;
        fileInput.value = '';
        infoContainer.style.display = 'none';
        actionBtnContainer.style.display = 'none';
        customOptionsContainer.style.display = 'none';
        
        meta1Container.style.display = 'none';
        meta2Container.style.display = 'none';
        compressedSizeContainer.style.display = 'none';
    }
});
