// HawaTTS Dataset Builder - Frontend Application
class HawaTTSApp {
    constructor() {
        this.jobId = null;
        this.ws = null;
        this.uploadedFile = null;
        this.startTime = null;

        this.init();
    }

    init() {
        this.setupEventListeners();
        this.setupDragAndDrop();
    }

    setupEventListeners() {
        // Upload zone click
        const uploadZone = document.getElementById('uploadZone');
        const fileInput = document.getElementById('fileInput');

        uploadZone.addEventListener('click', () => {
            fileInput.click();
        });

        // File input change
        fileInput.addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                this.handleFileSelect(e.target.files[0]);
            }
        });

        // Start processing button
        document.getElementById('startBtn').addEventListener('click', () => {
            this.startProcessing();
        });

        // Clear logs button
        document.getElementById('clearLogsBtn').addEventListener('click', () => {
            this.clearLogs();
        });

        // Download button
        document.getElementById('downloadBtn').addEventListener('click', () => {
            this.downloadResults();
        });

        // New job button
        document.getElementById('newJobBtn').addEventListener('click', () => {
            this.resetApp();
        });

        // Retry button
        document.getElementById('retryBtn').addEventListener('click', () => {
            this.resetApp();
        });
    }

    setupDragAndDrop() {
        const uploadZone = document.getElementById('uploadZone');

        uploadZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadZone.classList.add('drag-over');
        });

        uploadZone.addEventListener('dragleave', () => {
            uploadZone.classList.remove('drag-over');
        });

        uploadZone.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadZone.classList.remove('drag-over');

            if (e.dataTransfer.files.length > 0) {
                this.handleFileSelect(e.dataTransfer.files[0]);
            }
        });
    }

    handleFileSelect(file) {
        // Validate file type
        const validTypes = ['audio/wav', 'audio/mpeg', 'audio/mp3', 'audio/flac', 'audio/m4a', 'audio/x-m4a'];
        if (!validTypes.some(type => file.type.includes(type.split('/')[1]))) {
            this.showError('Invalid file type. Please upload a WAV, MP3, FLAC, or M4A file.');
            return;
        }

        this.uploadedFile = file;
        this.uploadFile(file);
    }

    async uploadFile(file) {
        const formData = new FormData();
        formData.append('file', file);

        // Show upload progress
        document.getElementById('uploadProgressContainer').style.display = 'block';

        try {
            const xhr = new XMLHttpRequest();

            // Track upload progress
            xhr.upload.addEventListener('progress', (e) => {
                if (e.lengthComputable) {
                    const percentComplete = (e.loaded / e.total) * 100;
                    this.updateUploadProgress(percentComplete);
                }
            });

            xhr.addEventListener('load', () => {
                if (xhr.status === 200) {
                    const response = JSON.parse(xhr.responseText);
                    this.jobId = response.job_id;
                    this.showFileInfo(file);
                } else {
                    this.showError('Upload failed. Please try again.');
                }
            });

            xhr.addEventListener('error', () => {
                this.showError('Upload failed. Please check your connection.');
            });

            xhr.open('POST', '/api/upload');
            xhr.send(formData);

        } catch (error) {
            console.error('Upload error:', error);
            this.showError('Upload failed. Please try again.');
        }
    }

    updateUploadProgress(percent) {
        const progressFill = document.getElementById('uploadProgress');
        const progressPercentage = document.getElementById('uploadPercentage');

        progressFill.style.width = `${percent}%`;
        progressPercentage.textContent = `${Math.round(percent)}%`;
    }

    showFileInfo(file) {
        // Hide upload zone and progress
        document.getElementById('uploadZone').style.display = 'none';
        document.getElementById('uploadProgressContainer').style.display = 'none';

        // Show file info
        const fileInfo = document.getElementById('fileInfo');
        const fileName = document.getElementById('fileName');
        const fileSize = document.getElementById('fileSize');

        fileName.textContent = file.name;
        fileSize.textContent = this.formatFileSize(file.size);
        fileInfo.style.display = 'block';
    }

    async startProcessing() {
        if (!this.jobId) {
            this.showError('No file uploaded.');
            return;
        }

        this.startTime = Date.now();

        // Hide upload section
        document.getElementById('uploadSection').style.display = 'none';

        // Show processing section
        document.getElementById('processingSection').style.display = 'block';

        // Connect WebSocket
        this.connectWebSocket();

        // Start job
        try {
            const response = await fetch(`/api/jobs/${this.jobId}/start`, {
                method: 'POST'
            });

            if (!response.ok) {
                throw new Error('Failed to start processing');
            }

        } catch (error) {
            console.error('Start processing error:', error);
            this.showError('Failed to start processing. Please try again.');
        }
    }

    connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/${this.jobId}`;

        this.ws = new WebSocket(wsUrl);

        this.ws.onopen = () => {
            console.log('WebSocket connected');
            this.addLog('Connected to processing server', 'success');
        };

        this.ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleWebSocketMessage(data);
        };

        this.ws.onerror = (error) => {
            console.error('WebSocket error:', error);
            this.addLog('Connection error', 'error');
        };

        this.ws.onclose = () => {
            console.log('WebSocket disconnected');
        };
    }

    handleWebSocketMessage(data) {
        switch (data.type) {
            case 'log':
                this.addLog(data.message, data.level || 'info');
                break;

            case 'progress':
                this.updateProgress(data.percent, data.message);
                break;

            case 'status':
                this.updateStatus(data.status);
                break;

            case 'complete':
                this.handleCompletion(data);
                break;

            case 'error':
                this.handleError(data.message);
                break;
        }
    }

    addLog(message, level = 'info') {
        const logContent = document.getElementById('logContent');
        const logEntry = document.createElement('div');
        logEntry.className = `log-entry ${level}`;

        const time = new Date().toLocaleTimeString('en-US', {
            hour12: false,
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        });

        logEntry.innerHTML = `
            <span class="log-time">${time}</span>
            <span class="log-message">${this.escapeHtml(message)}</span>
        `;

        logContent.appendChild(logEntry);
        logContent.scrollTop = logContent.scrollHeight;
    }

    clearLogs() {
        const logContent = document.getElementById('logContent');
        logContent.innerHTML = '<div class="log-entry"><span class="log-time">--:--:--</span><span class="log-message">Logs cleared</span></div>';
    }

    updateProgress(percent, message) {
        const progressFill = document.getElementById('progressFill');
        const progressPercentage = document.getElementById('progressPercentage');
        const progressLabel = document.getElementById('progressLabel');

        progressFill.style.width = `${percent}%`;
        progressPercentage.textContent = `${Math.round(percent)}%`;

        if (message) {
            progressLabel.textContent = message;
        }
    }

    updateStatus(status) {
        const statusText = document.getElementById('processingStatus');
        statusText.textContent = status;
    }

    async handleCompletion(data) {
        // Close WebSocket
        if (this.ws) {
            this.ws.close();
        }

        // Calculate processing time
        const processingTime = this.startTime ? Math.round((Date.now() - this.startTime) / 1000) : 0;

        // Hide processing section
        document.getElementById('processingSection').style.display = 'none';

        // Show results section
        document.getElementById('resultsSection').style.display = 'block';

        // Update stats
        if (data.stats) {
            document.getElementById('totalDuration').textContent = data.stats.total_duration || '--';
            document.getElementById('segmentCount').textContent = data.stats.segment_count || '--';
        }
        document.getElementById('processingTime').textContent = this.formatTime(processingTime);

        // Fetch final job status for accurate stats
        try {
            const response = await fetch(`/api/jobs/${this.jobId}`);
            if (response.ok) {
                const jobData = await response.json();
                if (jobData.stats) {
                    document.getElementById('totalDuration').textContent = jobData.stats.total_duration || '--';
                    document.getElementById('segmentCount').textContent = jobData.stats.segment_count || '--';
                }
            }
        } catch (error) {
            console.error('Error fetching job stats:', error);
        }
    }

    handleError(message) {
        // Close WebSocket
        if (this.ws) {
            this.ws.close();
        }

        // Hide processing section
        document.getElementById('processingSection').style.display = 'none';

        // Show error section
        document.getElementById('errorSection').style.display = 'block';
        document.getElementById('errorMessage').textContent = message || 'An error occurred during processing';
    }

    async downloadResults() {
        if (!this.jobId) return;

        try {
            const response = await fetch(`/api/jobs/${this.jobId}/download`);

            if (!response.ok) {
                throw new Error('Download failed');
            }

            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `hawatts_dataset_${this.jobId}.zip`;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);

        } catch (error) {
            console.error('Download error:', error);
            this.showError('Failed to download results. Please try again.');
        }
    }

    resetApp() {
        // Reset state
        this.jobId = null;
        this.uploadedFile = null;
        this.startTime = null;

        // Close WebSocket if open
        if (this.ws) {
            this.ws.close();
            this.ws = null;
        }

        // Hide all sections except upload
        document.getElementById('uploadSection').style.display = 'block';
        document.getElementById('processingSection').style.display = 'none';
        document.getElementById('resultsSection').style.display = 'none';
        document.getElementById('errorSection').style.display = 'none';

        // Reset upload section
        document.getElementById('uploadZone').style.display = 'block';
        document.getElementById('uploadProgressContainer').style.display = 'none';
        document.getElementById('fileInfo').style.display = 'none';
        document.getElementById('fileInput').value = '';

        // Reset progress bars
        document.getElementById('uploadProgress').style.width = '0%';
        document.getElementById('uploadPercentage').textContent = '0%';
        document.getElementById('progressFill').style.width = '0%';
        document.getElementById('progressPercentage').textContent = '0%';

        // Clear logs
        this.clearLogs();
    }

    showError(message) {
        // Simple error display - could be enhanced with a toast notification
        alert(message);
    }

    // Utility functions
    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';

        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));

        return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
    }

    formatTime(seconds) {
        if (seconds < 60) {
            return `${seconds}s`;
        } else if (seconds < 3600) {
            const mins = Math.floor(seconds / 60);
            const secs = seconds % 60;
            return `${mins}m ${secs}s`;
        } else {
            const hours = Math.floor(seconds / 3600);
            const mins = Math.floor((seconds % 3600) / 60);
            return `${hours}h ${mins}m`;
        }
    }

    escapeHtml(text) {
        const map = {
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        };
        return text.replace(/[&<>"']/g, m => map[m]);
    }
}

// Initialize app when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.app = new HawaTTSApp();
});
