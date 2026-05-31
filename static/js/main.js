/**
 * 智能错题分析助手 - 主JavaScript文件（重构版本）
 * 所有前端逻辑集中在此文件
 * 
 * 重构目标：
 * 1. 修复点击会话历史时无法切换到聊天界面的bug
 * 2. 修复切换会话时材料侧边栏不会隐藏的bug
 * 3. 提高代码可读性：更多注释、提取全局常量、简化实现
 */

// ==================== 全局常量定义 ====================
const APP_CONSTANTS = {
    // 页面状态常量
    PAGE_UPLOAD: 'upload',
    PAGE_CHAT: 'chat',
    
    // 消息类型常量
    MESSAGE_TYPE_AI: 'ai',
    MESSAGE_TYPE_USER: 'user',
    
    // 文件类型常量
    FILE_TYPE_PAPER: 'paper',
    FILE_TYPE_ANSWER_SHEET: 'answerSheet',
    FILE_TYPE_ANSWER_INFO: 'answerInfo',
    
    // 上传区域ID映射
    UPLOAD_ZONE_IDS: {
        PAPER: 'paperUploadZone',
        ANSWER_SHEET: 'answerSheetUploadZone',
        ANSWER_INFO: 'answerInfoUploadZone'
    },
    
    // 颜色常量
    COLORS: {
        PRIMARY: '#4a6fa5',
        SUCCESS: '#2ed573',
        AI_AVATAR: '#4a6fa5',
        USER_AVATAR: '#2ed573',
        BORDER_DEFAULT: '#b8c4d6',
        BORDER_DRAGOVER: '#4a6fa5',
        BACKGROUND_DRAGOVER: '#f8fafc'
    },
    
    // 初始AI消息
    INITIAL_AI_MESSAGE: `您好！我是智能错题分析助手。我已经收到您上传的材料，可以开始分析您的错题了。

您可以向我提问关于错题的任何问题，比如：
• 这道题为什么错了？
• 相关的知识点是什么？
• 如何避免类似的错误？
• 请给我一些学习建议。`,
    
    // 系统提示词（用于AI对话）
    SYSTEM_PROMPT: `你是一个智能错题分析助手，专门帮助中学生分析错题。
你的任务是根据学生上传的试卷、答题卡和答题情况，分析错题原因，定位知识点，提供改进建议。
请用专业但友好的语言回答，帮助学生学习进步。`,
    
    // 错误消息
    ERROR_MESSAGES: {
        NO_FILES: '请至少上传一个文件或输入答题情况',
        UPLOAD_FAILED: '上传失败',
        CHAT_FAILED: '发送消息失败',
        GENERATE_REPORT_FAILED: '生成报告失败',
        LOAD_SESSIONS_FAILED: '加载会话列表失败',
        LOAD_REPORTS_FAILED: '加载报告列表失败',
        AI_SERVICE_UNAVAILABLE: '抱歉，AI服务暂时不可用'
    },
    
    // 进度文本
    PROGRESS_TEXTS: {
        PREPARING: '准备上传...',
        UPLOADING: '上传中...',
        UPLOAD_COMPLETE: '上传完成，正在分析...'
    }
};

// ==================== 全局状态管理 ====================
const AppState = {
    // 当前会话状态
    currentSession: null,
    sessions: [],
    
    // 上传的文件信息（多文件支持：数组）
    uploadedFiles: {
        [APP_CONSTANTS.FILE_TYPE_PAPER]: [],
        [APP_CONSTANTS.FILE_TYPE_ANSWER_SHEET]: [],
        [APP_CONSTANTS.FILE_TYPE_ANSWER_INFO]: []
    },
    
    // 聊天消息历史
    chatHistory: [],
    
    // 当前页面状态
    currentPage: APP_CONSTANTS.PAGE_UPLOAD, // 默认显示上传页面
    materialSidebarVisible: false,
    
    // 报告数据
    reports: []
};

// ==================== DOM元素缓存 ====================
const DOM = {};

/**
 * 初始化应用
 */
document.addEventListener('DOMContentLoaded', function() {
    console.log('智能错题分析助手 - 前端初始化（重构版本）');
    
    cacheDOMElements();
    initEventListeners();
    initState();
    render();
});

/**
 * 缓存DOM元素
 */
function cacheDOMElements() {
    // 页面切换元素
    DOM.uploadSection = document.getElementById('uploadSection');
    DOM.chatSection = document.getElementById('chatSection');
    DOM.materialSidebar = document.getElementById('materialSidebar');
    
    // 上传区域元素
    DOM.paperUploadZone = document.getElementById(APP_CONSTANTS.UPLOAD_ZONE_IDS.PAPER);
    DOM.paperFile = document.getElementById('paperFile');
    DOM.paperFileInfo = document.getElementById('paperFileInfo');
    DOM.paperFileList = document.getElementById('paperFileList');
    
    DOM.answerSheetUploadZone = document.getElementById(APP_CONSTANTS.UPLOAD_ZONE_IDS.ANSWER_SHEET);
    DOM.answerSheetFile = document.getElementById('answerSheetFile');
    DOM.answerSheetFileInfo = document.getElementById('answerSheetFileInfo');
    DOM.answerSheetFileList = document.getElementById('answerSheetFileList');
    
    DOM.answerInfoUploadZone = document.getElementById(APP_CONSTANTS.UPLOAD_ZONE_IDS.ANSWER_INFO);
    DOM.answerInfoFile = document.getElementById('answerInfoFile');
    DOM.answerInfoText = document.getElementById('answerInfoText');
    DOM.answerInfoFileInfo = document.getElementById('answerInfoFileInfo');
    DOM.answerInfoFileList = document.getElementById('answerInfoFileList');
    
    // 按钮元素
    DOM.analyzeBtn = document.getElementById('analyzeBtn');
    DOM.resetBtn = document.getElementById('resetBtn');
    DOM.newSessionBtn = document.getElementById('newSessionBtn');
    DOM.generateReportBtn = document.getElementById('generateReportBtn');
    DOM.backToUploadBtn = document.getElementById('backToUploadBtn');
    DOM.toggleMaterialPreview = document.getElementById('toggleMaterialPreview');
    DOM.closeMaterialPreview = document.getElementById('closeMaterialPreview');
    DOM.sendMessageBtn = document.getElementById('sendMessageBtn');
    DOM.clearChatBtn = document.getElementById('clearChatBtn');
    DOM.chatInput = document.getElementById('chatInput');
    
    // 进度元素
    DOM.uploadProgress = document.getElementById('uploadProgress');
    DOM.progressFill = document.getElementById('progressFill');
    DOM.progressText = document.getElementById('progressText');
    
    // 聊天区域元素
    DOM.chatMessages = document.getElementById('chatMessages');
    
    // 预览区域元素
    DOM.paperPreview = document.getElementById('paperPreview');
    DOM.answerSheetPreview = document.getElementById('answerSheetPreview');
    DOM.answerInfoPreview = document.getElementById('answerInfoPreview');
    
    // 会话列表元素
    DOM.sessionList = document.getElementById('sessionList');
}

/**
 * 初始化事件监听器
 */
function initEventListeners() {
    // 文件上传区域点击事件
    DOM.paperUploadZone?.addEventListener('click', () => DOM.paperFile?.click());
    DOM.answerSheetUploadZone?.addEventListener('click', () => DOM.answerSheetFile?.click());
    DOM.answerInfoUploadZone?.addEventListener('click', () => DOM.answerInfoFile?.click());
    
    // 文件选择变化事件
    DOM.paperFile?.addEventListener('change', (e) => handleFileChange(APP_CONSTANTS.FILE_TYPE_PAPER, e));
    DOM.answerSheetFile?.addEventListener('change', (e) => handleFileChange(APP_CONSTANTS.FILE_TYPE_ANSWER_SHEET, e));
    DOM.answerInfoFile?.addEventListener('change', (e) => handleFileChange(APP_CONSTANTS.FILE_TYPE_ANSWER_INFO, e));
    
    // 文本区域输入事件
    DOM.answerInfoText?.addEventListener('input', handleAnswerInfoTextChange);
    
    // 拖放事件
    initDragAndDrop();
    
    // 按钮点击事件
    DOM.analyzeBtn?.addEventListener('click', handleAnalyzeClick);
    DOM.resetBtn?.addEventListener('click', handleResetClick);
    DOM.newSessionBtn?.addEventListener('click', handleNewSessionClick);
    DOM.generateReportBtn?.addEventListener('click', handleGenerateReportClick);
    DOM.backToUploadBtn?.addEventListener('click', handleBackToUploadClick);
    DOM.toggleMaterialPreview?.addEventListener('click', toggleMaterialSidebar);
    DOM.closeMaterialPreview?.addEventListener('click', toggleMaterialSidebar);
    DOM.sendMessageBtn?.addEventListener('click', handleSendMessage);
    DOM.clearChatBtn?.addEventListener('click', handleClearChat);
    
    // 聊天输入框回车事件
    DOM.chatInput?.addEventListener('keypress', function(e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSendMessage();
        }
    });
    
    // 会话列表事件委托
    DOM.sessionList?.addEventListener('click', handleSessionListClick);
}

/**
 * 初始化拖放功能
 */
function initDragAndDrop() {
    const uploadZones = [
        DOM.paperUploadZone,
        DOM.answerSheetUploadZone,
        DOM.answerInfoUploadZone
    ].filter(zone => zone !== null);
    
    uploadZones.forEach(zone => {
        zone.addEventListener('dragover', function(e) {
            e.preventDefault();
            this.style.borderColor = APP_CONSTANTS.COLORS.BORDER_DRAGOVER;
            this.style.backgroundColor = APP_CONSTANTS.COLORS.BACKGROUND_DRAGOVER;
        });
        
        zone.addEventListener('dragleave', function(e) {
            e.preventDefault();
            this.style.borderColor = APP_CONSTANTS.COLORS.BORDER_DEFAULT;
            this.style.backgroundColor = 'white';
        });
        
        zone.addEventListener('drop', function(e) {
            e.preventDefault();
            this.style.borderColor = APP_CONSTANTS.COLORS.BORDER_DEFAULT;
            this.style.backgroundColor = 'white';
            
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                handleFileDrop(this.id, files[0]);
            }
        });
    });
}

// ==================== 文件处理函数 ====================

/**
 * 处理文件选择变化
 * @param {string} fileType - 文件类型
 * @param {Event} e - 事件对象
 */
function handleFileChange(fileType, e) {
    const files = e.target.files;
    if (files && files.length > 0) {
        // 多文件：添加到数组
        Array.from(files).forEach(file => {
            updateFileInfo(fileType, file);
            updatePreview(fileType, file);
            // 添加到文件列表显示
            addFileToList(fileType, file);
        });
    }
}

/**
 * 处理答题情况文本输入变化
 */
function handleAnswerInfoTextChange() {
    const text = DOM.answerInfoText.value.trim();
    if (text) {
        AppState.uploadedFiles[APP_CONSTANTS.FILE_TYPE_ANSWER_INFO] = {
            type: 'text',
            content: text,
            name: '文本输入'
        };
        updatePreview(APP_CONSTANTS.FILE_TYPE_ANSWER_INFO, { type: 'text', content: text });
    }
}

/**
 * 处理文件拖放
 * @param {string} zoneId - 拖放区域ID
 * @param {File} file - 拖放的文件
 */
function handleFileDrop(zoneId, file) {
    let fileType;
    switch (zoneId) {
        case APP_CONSTANTS.UPLOAD_ZONE_IDS.PAPER:
            fileType = APP_CONSTANTS.FILE_TYPE_PAPER;
            break;
        case APP_CONSTANTS.UPLOAD_ZONE_IDS.ANSWER_SHEET:
            fileType = APP_CONSTANTS.FILE_TYPE_ANSWER_SHEET;
            break;
        case APP_CONSTANTS.UPLOAD_ZONE_IDS.ANSWER_INFO:
            fileType = APP_CONSTANTS.FILE_TYPE_ANSWER_INFO;
            break;
        default:
            return;
    }
    
    updateFileInfo(fileType, file);
    updatePreview(fileType, file);
}

/**
 * 更新文件信息显示
 * @param {string} fileType - 文件类型
 * @param {File|Object} file - 文件对象或文本对象
 */
function updateFileInfo(fileType, file) {
    const fileInfoEl = document.getElementById(`${fileType}FileInfo`);
    if (!fileInfoEl) return;
    
    if (file && file.name && file.size !== undefined) {
        // 确保是数组
        if (!Array.isArray(AppState.uploadedFiles[fileType])) {
            AppState.uploadedFiles[fileType] = [];
        }
        // 添加到数组
        AppState.uploadedFiles[fileType].push({
            file: file,
            name: file.name,
            size: formatFileSize(file.size),
            type: file.type
        });
        
        const count = AppState.uploadedFiles[fileType].length;
        fileInfoEl.textContent = `已选择 ${count} 个文件`;
        fileInfoEl.style.color = APP_CONSTANTS.COLORS.SUCCESS;
    } else if (file && file.type === 'text') {
        AppState.uploadedFiles[fileType] = file;
        fileInfoEl.textContent = '文本内容已输入';
        fileInfoEl.style.color = APP_CONSTANTS.COLORS.SUCCESS;
    }
}

/**
 * 更新预览区域
 * @param {string} fileType - 文件类型
 * @param {File|Object} file - 文件对象或文本对象
 */
function updatePreview(fileType, file) {
    const previewEl = document.getElementById(`${fileType}Preview`);
    if (!previewEl) return;
    
    if (!file) {
        previewEl.innerHTML = '<p class="no-material">尚未上传</p>';
        return;
    }
    
    if (file.type && file.type.startsWith('image/')) {
        // 图片预览
        const reader = new FileReader();
        reader.onload = function(e) {
            previewEl.innerHTML = `
                <img src="${e.target.result}" alt="${file.name}" style="max-width: 100%; max-height: 200px; border-radius: 4px;">
                <p style="margin-top: 0.5rem; font-size: 0.8rem; color: #666;">${file.name}</p>
            `;
        };
        reader.readAsDataURL(file);
    } else if (file.type === 'text') {
        // 文本预览
        const textContent = file.content || '文本内容';
        previewEl.innerHTML = `
            <div style="background: white; padding: 0.5rem; border-radius: 4px; max-height: 150px; overflow-y: auto;">
                <p style="margin: 0; font-size: 0.9rem; line-height: 1.4;">${textContent.substring(0, 200)}${textContent.length > 200 ? '...' : ''}</p>
            </div>
        `;
    } else {
        // 其他文件类型
        previewEl.innerHTML = `
            <div style="text-align: center;">
                <i class="fas fa-file" style="font-size: 3rem; color: ${APP_CONSTANTS.COLORS.PRIMARY}; margin-bottom: 0.5rem;"></i>
                <p style="font-size: 0.9rem; color: #666;">${file.name}</p>
                <p style="font-size: 0.8rem; color: #999;">${formatFileSize(file.size)}</p>
            </div>
        `;
    }
}

/**
 * 添加文件到文件列表显示
 * @param {string} fileType - 文件类型
 * @param {File} file - 文件对象
 */
function addFileToList(fileType, file) {
    const listMap = {
        [APP_CONSTANTS.FILE_TYPE_PAPER]: DOM.paperFileList,
        [APP_CONSTANTS.FILE_TYPE_ANSWER_SHEET]: DOM.answerSheetFileList,
        [APP_CONSTANTS.FILE_TYPE_ANSWER_INFO]: DOM.answerInfoFileList
    };
    const listEl = listMap[fileType];
    if (!listEl || !file || !file.name) return;
    
    const fileItem = document.createElement('div');
    fileItem.className = 'file-item';
    const icon = file.type && file.type.startsWith('image/') ? 'fa-image' : 'fa-file';
    fileItem.innerHTML = `
        <i class="fas ${icon}"></i>
        <span class="file-name">${file.name}</span>
        <span class="file-size">${formatFileSize(file.size)}</span>
        <button class="file-remove-btn" title="移除">&times;</button>
    `;
    
    // 移除按钮事件
    fileItem.querySelector('.file-remove-btn').addEventListener('click', (e) => {
        e.stopPropagation();
        removeFileFromList(fileType, file.name, fileItem);
    });
    
    listEl.appendChild(fileItem);
}

/**
 * 从文件列表中移除文件
 * @param {string} fileType - 文件类型
 * @param {string} fileName - 文件名
 * @param {HTMLElement} fileItem - DOM元素
 */
function removeFileFromList(fileType, fileName, fileItem) {
    // 从DOM移除
    fileItem.remove();
    
    // 从 AppState 移除
    if (Array.isArray(AppState.uploadedFiles[fileType])) {
        AppState.uploadedFiles[fileType] = AppState.uploadedFiles[fileType].filter(f => f.name !== fileName);
    }
    
    // 清空对应 file input 的 value，确保再次选择同一文件时能触发 change 事件
    const inputMap = {
        [APP_CONSTANTS.FILE_TYPE_PAPER]: DOM.paperFile,
        [APP_CONSTANTS.FILE_TYPE_ANSWER_SHEET]: DOM.answerSheetFile,
        [APP_CONSTANTS.FILE_TYPE_ANSWER_INFO]: DOM.answerInfoFile
    };
    const fileInput = inputMap[fileType];
    if (fileInput) {
        fileInput.value = '';
    }
    
    // 更新文件信息
    const fileInfoEl = document.getElementById(`${fileType}FileInfo`);
    if (fileInfoEl) {
        const count = Array.isArray(AppState.uploadedFiles[fileType]) ? AppState.uploadedFiles[fileType].length : 0;
        if (count > 0) {
            fileInfoEl.textContent = `已选择 ${count} 个文件`;
            fileInfoEl.style.color = APP_CONSTANTS.COLORS.SUCCESS;
        } else {
            fileInfoEl.textContent = '';
        }
    }
}

// ==================== 按钮点击处理函数 ====================

/**
 * 处理"开始分析"按钮点击
 */
async function handleAnalyzeClick() {
    // 检查是否有文件上传（支持数组或文本对象）
    const hasFiles = Object.entries(AppState.uploadedFiles).some(([key, files]) => {
        if (Array.isArray(files)) {
            return files.length > 0;
        }
        // 文本对象（answerInfo）
        return files !== null && files !== undefined;
    });
    if (!hasFiles) {
        alert(APP_CONSTANTS.ERROR_MESSAGES.NO_FILES);
        return;
    }
    
    showUploadProgress();
    
    try {
        const formData = new FormData();
        
        // 添加多文件到FormData
        Object.entries(AppState.uploadedFiles).forEach(([key, files]) => {
            if (Array.isArray(files)) {
                files.forEach(fileObj => {
                    if (fileObj && fileObj.file) {
                        formData.append(key, fileObj.file, fileObj.name);
                    }
                });
            } else if (key === APP_CONSTANTS.FILE_TYPE_ANSWER_INFO && files && files.type === 'text') {
                formData.append('answerInfoText', files.content);
            }
        });
        
        // 添加学科选择
        const subjectSelect = document.getElementById('subjectSelect');
        if (subjectSelect && subjectSelect.value) {
            formData.append('subject', subjectSelect.value);
        }
        
        simulateUploadProgress();
        
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });
        
        const result = await response.json();
        
        if (result.success) {
            AppState.currentSession = result.data.sessionId;
            hideUploadProgress();
            
            // 添加初始AI消息
            addMessage(APP_CONSTANTS.MESSAGE_TYPE_AI, APP_CONSTANTS.INITIAL_AI_MESSAGE);
            
            // 切换到聊天界面
            switchToChatPage();
            
            // 加载会话列表
            loadSessions();
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('上传失败:', error);
        alert(`${APP_CONSTANTS.ERROR_MESSAGES.UPLOAD_FAILED}: ${error.message}`);
        hideUploadProgress();
    }
}

/**
 * 处理"重置"按钮点击
 */
function handleResetClick() {
    // 重置上传状态
    AppState.uploadedFiles = {
        [APP_CONSTANTS.FILE_TYPE_PAPER]: [],
        [APP_CONSTANTS.FILE_TYPE_ANSWER_SHEET]: [],
        [APP_CONSTANTS.FILE_TYPE_ANSWER_INFO]: []
    };
    
    // 重置文件输入
    DOM.paperFile.value = '';
    DOM.answerSheetFile.value = '';
    DOM.answerInfoFile.value = '';
    DOM.answerInfoText.value = '';
    
    // 重置文件信息显示
    DOM.paperFileInfo.textContent = '';
    DOM.answerSheetFileInfo.textContent = '';
    DOM.answerInfoFileInfo.textContent = '';

    // 清空文件列表显示
    [DOM.paperFileList, DOM.answerSheetFileList, DOM.answerInfoFileList].forEach(list => {
        if (list) list.innerHTML = '';
    });
    
    // 重置预览
    updatePreview(APP_CONSTANTS.FILE_TYPE_PAPER, null);
    updatePreview(APP_CONSTANTS.FILE_TYPE_ANSWER_SHEET, null);
    updatePreview(APP_CONSTANTS.FILE_TYPE_ANSWER_INFO, null);
    
    hideUploadProgress();
}

/**
 * 处理"新建会话"按钮点击
 */
async function handleNewSessionClick() {
    // 重构功能：切换到材料上传页面
    // 如果当前是聊天页面，则隐藏它，显示上传页面
    switchToUploadPage();
    
    // 可选：同时重置上传区域的状态（与重置按钮功能类似）
    handleResetClick();
    // 重新渲染会话列表，修复点击新建会话后，原先的显示的会话仍然高亮的bug
    renderSessionList();
}

/**
 * 处理"生成报告"按钮点击
 */
async function handleGenerateReportClick() {
    if (!AppState.currentSession) {
        alert('请先上传文件并开始分析');
        return;
    }
    
    // 显示"正在生成"弹窗
    const modalId = 'generating-modal-' + Date.now();
    const modalHtml = `
        <div id="${modalId}" class="generating-modal" style="
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background-color: rgba(0, 0, 0, 0.5);
            display: flex;
            justify-content: center;
            align-items: center;
            z-index: 9999;
        ">
            <div style="
                background-color: white;
                padding: 2rem;
                border-radius: 10px;
                text-align: center;
                box-shadow: 0 5px 20px rgba(0, 0, 0, 0.2);
                max-width: 400px;
                width: 90%;
            ">
                <div style="margin-bottom: 1rem;">
                    <i class="fas fa-spinner fa-spin" style="font-size: 2.5rem; color: #4a6fa5;"></i>
                </div>
                <h3 style="margin-bottom: 0.5rem; color: #333;">正在生成报告</h3>
                <p style="color: #666; margin-bottom: 1.5rem;">请稍候，这可能需要一些时间...</p>
                <div style="
                    height: 4px;
                    background-color: #f0f4f8;
                    border-radius: 2px;
                    overflow: hidden;
                    margin-bottom: 0.5rem;
                ">
                    <div style="
                        height: 100%;
                        background-color: #4a6fa5;
                        width: 0%;
                        animation: progress 2s infinite ease-in-out;
                    "></div>
                </div>
                <p style="font-size: 0.8rem; color: #999;">正在分析对话历史和材料内容</p>
            </div>
        </div>
    `;
    
    // 添加CSS动画
    const style = document.createElement('style');
    style.textContent = `
        @keyframes progress {
            0% { transform: translateX(-100%); width: 20%; }
            50% { transform: translateX(0%); width: 50%; }
            100% { transform: translateX(100%); width: 20%; }
        }
    `;
    document.head.appendChild(style);
    
    // 插入弹窗到页面
    const modalContainer = document.createElement('div');
    modalContainer.innerHTML = modalHtml;
    document.body.appendChild(modalContainer);
    
    try {
        const response = await fetch('/generate_report', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                sessionId: AppState.currentSession
            })
        });
        
        const result = await response.json();
        
        // 移除弹窗
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.remove();
        }
        if (style.parentNode) {
            style.remove();
        }
        
        if (result.success) {
            // 跳转到报告页面，传递报告ID
            window.location.href = `/report?reportId=${result.data.reportId}`;
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('生成报告失败:', error);
        
        // 移除弹窗
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.remove();
        }
        if (style.parentNode) {
            style.remove();
        }
        
        alert(`${APP_CONSTANTS.ERROR_MESSAGES.GENERATE_REPORT_FAILED}: ${error.message}`);
    }
}

/**
 * 处理"返回上传"按钮点击
 */
function handleBackToUploadClick() {
    switchToUploadPage();
}

/**
 * 处理"发送消息"按钮点击
 */
async function handleSendMessage() {
    const message = DOM.chatInput.value.trim();
    if (!message || !AppState.currentSession) return;
    
    // 添加用户消息到界面
    addMessage(APP_CONSTANTS.MESSAGE_TYPE_USER, message);
    
    // 清空输入框
    DOM.chatInput.value = '';
    
    // 添加"正在思考中"提示
    const thinkingMessageId = 'thinking-' + Date.now();
    const thinkingMessage = {
        id: thinkingMessageId,
        type: APP_CONSTANTS.MESSAGE_TYPE_AI,
        content: '正在思考中...',
        timestamp: new Date().toLocaleTimeString(),
        isThinking: true
    };
    
    // 直接操作DOM添加思考消息
    if (DOM.chatMessages) {
        const messageEl = document.createElement('div');
        messageEl.className = `message ${thinkingMessage.type}-message thinking-message`;
        messageEl.dataset.messageId = thinkingMessageId;
        
        const avatarIcon = thinkingMessage.type === APP_CONSTANTS.MESSAGE_TYPE_AI ? 'fa-robot' : 'fa-user';
        const avatarColor = thinkingMessage.type === APP_CONSTANTS.MESSAGE_TYPE_AI ? APP_CONSTANTS.COLORS.AI_AVATAR : APP_CONSTANTS.COLORS.USER_AVATAR;
        
        messageEl.innerHTML = `
            <div class="message-avatar" style="background-color: ${avatarColor};">
                <i class="fas ${avatarIcon}"></i>
            </div>
            <div class="message-content">
                <p>${thinkingMessage.content}</p>
                ${thinkingMessage.timestamp ? `<p class="message-time" style="font-size: 0.8rem; color: #999; margin-top: 0.5rem; text-align: right;">${thinkingMessage.timestamp}</p>` : ''}
            </div>
        `;
        
        DOM.chatMessages.appendChild(messageEl);
        DOM.chatMessages.scrollTop = DOM.chatMessages.scrollHeight;
    }
    
    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                sessionId: AppState.currentSession,
                message: message
            })
        });
        
        const result = await response.json();
        
        // 删除"正在思考中"消息
        const thinkingElement = document.querySelector(`.thinking-message[data-message-id="${thinkingMessageId}"]`);
        if (thinkingElement) {
            thinkingElement.remove();
        }
        
        if (result.success) {
            // 添加AI回复
            addMessage(APP_CONSTANTS.MESSAGE_TYPE_AI, result.data.response);
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('发送消息失败:', error);
        
        // 删除"正在思考中"消息
        const thinkingElement = document.querySelector(`.thinking-message[data-message-id="${thinkingMessageId}"]`);
        if (thinkingElement) {
            thinkingElement.remove();
        }
        
        addMessage(APP_CONSTANTS.MESSAGE_TYPE_AI, `${APP_CONSTANTS.ERROR_MESSAGES.AI_SERVICE_UNAVAILABLE}: ${error.message}`);
    }
}

/**
 * 处理"清空对话"按钮点击
 */
function handleClearChat() {
    if (confirm('确定要清空当前对话吗？')) {
        AppState.chatHistory = [];
        renderChatMessages();
    }
}

/**
 * 处理删除会话
 * @param {string} sessionId - 会话ID
 */
async function handleDeleteSession(sessionId) {
    if (!confirm('确定要删除这个会话吗？这将删除所有相关的聊天记录。')) {
        return;
    }
    
    try {
        const response = await fetch(`/delete_session/${sessionId}`, {
            method: 'DELETE'
        });
        
        const result = await response.json();
        
        if (result.success) {
            // 从状态中移除会话
            AppState.sessions = AppState.sessions.filter(session => session.id !== sessionId);
            
            // 如果删除的是当前会话，重置状态
            if (AppState.currentSession === sessionId) {
                AppState.currentSession = null;
                AppState.chatHistory = [];
                switchToUploadPage();
            }
            
            // 重新渲染会话列表
            renderSessionList();
            alert('会话删除成功');
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('删除会话失败:', error);
        alert(`删除会话失败: ${error.message}`);
    }
}

/**
 * 处理重命名会话
 * @param {string} sessionId - 会话ID
 */
async function handleRenameSession(sessionId) {
    const currentSession = AppState.sessions.find(s => s.id === sessionId);
    if (!currentSession) return;
    
    const newName = prompt('请输入新的会话名称:', currentSession.name);
    if (!newName || newName.trim() === '') return;
    
    try {
        const response = await fetch(`/rename_session/${sessionId}`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                newName: newName.trim()
            })
        });
        
        const result = await response.json();
        
        if (result.success) {
            // 更新状态中的会话名称
            const session = AppState.sessions.find(s => s.id === sessionId);
            if (session) {
                session.name = newName.trim();
            }
            
            // 重新渲染会话列表
            renderSessionList();
            alert('会话重命名成功');
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('重命名会话失败:', error);
        alert(`重命名会话失败: ${error.message}`);
    }
}

/**
 * 处理会话列表点击事件
 * @param {Event} e - 事件对象
 */
function handleSessionListClick(e) {
    const sessionItem = e.target.closest('.session-item');
    if (!sessionItem) return;
    
    const sessionId = sessionItem.dataset.sessionId;
    if (!sessionId) return;
    
    // 检查点击的是否是重命名按钮
    if (e.target.closest('.btn-rename')) {
        e.stopPropagation();
        handleRenameSession(sessionId);
        return;
    }
    
    // 检查点击的是否是删除按钮
    if (e.target.closest('.btn-delete')) {
        e.stopPropagation();
        handleDeleteSession(sessionId);
        return;
    }
    
    // 否则切换到指定会话（修复bug：必须切换到聊天界面）
    switchToSession(sessionId);
}

// ==================== API调用函数 ====================

/**
 * 加载会话列表
 */
async function loadSessions() {
    try {
        const response = await fetch('/get_sessions');
        const result = await response.json();
        
        if (result.success) {
            AppState.sessions = result.data.map(session => ({
                id: session.id,
                name: session.name,
                active: session.id === AppState.currentSession
            }));
            
            renderSessionList();
        }
    } catch (error) {
        console.error('加载会话列表失败:', error);
    }
}

/**
 * 加载报告列表
 */
async function loadReports() {
    try {
        const response = await fetch('/get_reports');
        const result = await response.json();
        
        if (result.success) {
            AppState.reports = result.data;
        }
    } catch (error) {
        console.error('加载报告列表失败:', error);
    }
}

/**
 * 加载会话消息历史
 * @param {string} sessionId - 会话ID
 */
async function loadSessionMessages(sessionId) {
    try {
        const response = await fetch(`/get_session_messages/${sessionId}`);
        const result = await response.json();
        
        if (result.success) {
            // 清空当前聊天历史
            AppState.chatHistory = [];
            
            // 将后端消息格式转换为前端格式
            result.data.messages.forEach(message => {
                const frontendMessage = {
                    id: AppState.chatHistory.length + 1,
                    type: message.type, // 'ai' 或 'user'
                    content: message.content,
                    timestamp: message.timestamp ? 
                        new Date(message.timestamp).toLocaleTimeString() : 
                        new Date().toLocaleTimeString()
                };
                AppState.chatHistory.push(frontendMessage);
            });
            
            renderChatMessages();
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('加载会话消息失败:', error);
        // 如果加载失败，清空当前消息并显示错误消息
        AppState.chatHistory = [];
        renderChatMessages();
        
        addMessage(APP_CONSTANTS.MESSAGE_TYPE_AI, `无法加载会话 "${sessionId}" 的消息历史: ${error.message}`);
    }
}

/**
 * 加载会话材料信息
 * @param {string} sessionId - 会话ID
 */
async function loadSessionMaterials(sessionId) {
    try {
        const response = await fetch(`/get_session_materials/${sessionId}`);
        const result = await response.json();
        
        if (result.success) {
            // 更新材料预览区域
            const materials = result.data.materials;
            
            // 更新试卷预览（支持多文件）
            if (materials.paper) {
                if (materials.paper.type === 'files' && materials.paper.exists && materials.paper.files) {
                    DOM.paperPreview.innerHTML = materials.paper.files.map(f => `
                        <div style="text-align: center; margin-bottom: 0.5rem; padding: 0.3rem; border-bottom: 1px solid #eee;">
                            <i class="fas fa-file-pdf" style="font-size: 2rem; color: ${APP_CONSTANTS.COLORS.PRIMARY}; margin-bottom: 0.25rem;"></i>
                            <p style="font-size: 0.8rem; color: #666;">${f.filename}</p>
                            <a href="${f.url}" target="_blank" style="font-size: 0.7rem; color: ${APP_CONSTANTS.COLORS.PRIMARY}; text-decoration: none;">
                                <i class="fas fa-external-link-alt"></i> 查看文件
                            </a>
                        </div>
                    `).join('');
                } else {
                    DOM.paperPreview.innerHTML = '<p class="no-material">未上传试卷</p>';
                }
            } else {
                DOM.paperPreview.innerHTML = '<p class="no-material">未上传试卷</p>';
            }
            
            // 更新答题卡预览（支持多文件）
            if (materials.answerSheet) {
                if (materials.answerSheet.type === 'files' && materials.answerSheet.exists && materials.answerSheet.files) {
                    DOM.answerSheetPreview.innerHTML = materials.answerSheet.files.map(f => `
                        <div style="margin-bottom: 0.5rem; padding: 0.3rem; text-align: center;">
                            <img src="${f.url}" alt="${f.filename}" 
                                 style="max-width: 100%; max-height: 150px; border-radius: 4px; cursor: pointer;" 
                                 onclick="window.open('${f.url}', '_blank')">
                            <p style="margin-top: 0.25rem; font-size: 0.75rem; color: #666;">${f.filename}</p>
                        </div>
                    `).join('');
                } else {
                    DOM.answerSheetPreview.innerHTML = '<p class="no-material">未上传答题卡</p>';
                }
            } else {
                DOM.answerSheetPreview.innerHTML = '<p class="no-material">未上传答题卡</p>';
            }
            
            // 更新答题情况预览（支持多文件+文本）
            if (materials.answerInfo) {
                if (materials.answerInfo.type === 'files' && materials.answerInfo.exists && materials.answerInfo.files) {
                    DOM.answerInfoPreview.innerHTML = materials.answerInfo.files.map(f => `
                        <div style="text-align: center; margin-bottom: 0.5rem; padding: 0.3rem; border-bottom: 1px solid #eee;">
                            <i class="fas fa-file-alt" style="font-size: 2rem; color: ${APP_CONSTANTS.COLORS.PRIMARY}; margin-bottom: 0.25rem;"></i>
                            <p style="font-size: 0.8rem; color: #666;">${f.filename}</p>
                            <a href="${f.url}" target="_blank" style="font-size: 0.7rem; color: ${APP_CONSTANTS.COLORS.PRIMARY}; text-decoration: none;">
                                <i class="fas fa-external-link-alt"></i> 查看文件
                            </a>
                        </div>
                    `).join('');
                    if (materials.answerInfo.text_content) {
                        DOM.answerInfoPreview.innerHTML += `
                            <div style="background: white; padding: 0.5rem; border-radius: 4px; max-height: 150px; overflow-y: auto;">
                                <p style="font-size: 0.7rem; color: #999;">文本内容：</p>
                                <p style="margin: 0; font-size: 0.9rem; line-height: 1.4;">${materials.answerInfo.text_content.substring(0, 200)}${(materials.answerInfo.text_content || '').length > 200 ? '...' : ''}</p>
                            </div>
                        `;
                    }
                } else if (materials.answerInfo.type === 'text') {
                    const textContent = materials.answerInfo.content || '';
                    DOM.answerInfoPreview.innerHTML = `
                        <div style="background: white; padding: 0.5rem; border-radius: 4px; max-height: 150px; overflow-y: auto;">
                            <p style="margin: 0; font-size: 0.9rem; line-height: 1.4;">${textContent.substring(0, 200)}${textContent.length > 200 ? '...' : ''}</p>
                        </div>
                        <p style="font-size: 0.7rem; color: #999; margin-top: 0.2rem;">文本答题情况</p>
                    `;
                } else {
                    DOM.answerInfoPreview.innerHTML = '<p class="no-material">未上传答题情况</p>';
                }
            } else {
                DOM.answerInfoPreview.innerHTML = '<p class="no-material">未上传答题情况</p>';
            }
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('加载会话材料失败:', error);
        // 如果加载失败，显示默认内容
        DOM.paperPreview.innerHTML = '<p class="no-material">材料加载失败</p>';
        DOM.answerSheetPreview.innerHTML = '<p class="no-material">材料加载失败</p>';
        DOM.answerInfoPreview.innerHTML = '<p class="no-material">材料加载失败</p>';
    }
}

// ==================== 页面切换函数 ====================

/**
 * 切换到上传页面（新建会话）
 */
function switchToUploadPage() {
    // 把所有的session都设成 no active，使得高光消失
    AppState.sessions.forEach(session => {
        session.active = false;
    });

    AppState.currentPage = APP_CONSTANTS.PAGE_UPLOAD;
    AppState.currentSession = null; // 清空当前会话
    AppState.chatHistory = []; // 清空聊天历史
    AppState.materialSidebarVisible = false; // 隐藏材料侧边栏
    render();
}

/**
 * 切换到聊天页面（用于分析完成后）
 */
function switchToChatPage() {
    AppState.currentPage = APP_CONSTANTS.PAGE_CHAT;
    AppState.materialSidebarVisible = false; // 默认隐藏材料侧边栏
    render();
}

/**
 * 切换到指定会话
 * @param {string} sessionId - 会话ID
 */
async function switchToSession(sessionId) {
    // 更新会话状态
    AppState.sessions.forEach(session => {
        session.active = session.id === sessionId;
    });
    
    AppState.currentSession = sessionId;
    
    // 修复bug：必须切换到聊天界面
    AppState.currentPage = APP_CONSTANTS.PAGE_CHAT;
    
    // 修复bug：切换会话时隐藏材料侧边栏
    AppState.materialSidebarVisible = false;
    
    // 重新渲染会话列表
    renderSessionList();
    
    // 加载该会话的消息历史
    await loadSessionMessages(sessionId);
    
    // 加载该会话的材料信息
    await loadSessionMaterials(sessionId);
    
    // 渲染页面
    render();
}

/**
 * 切换材料侧边栏显示/隐藏
 */
function toggleMaterialSidebar() {
    AppState.materialSidebarVisible = !AppState.materialSidebarVisible;
    render();
}

// ==================== 进度显示函数 ====================

/**
 * 显示上传进度条
 */
function showUploadProgress() {
    if (!DOM.uploadProgress || !DOM.progressFill || !DOM.progressText) return;
    
    DOM.uploadProgress.style.display = 'block';
    DOM.progressFill.style.width = '0%';
    DOM.progressText.textContent = APP_CONSTANTS.PROGRESS_TEXTS.PREPARING;
}

/**
 * 隐藏上传进度条
 */
function hideUploadProgress() {
    if (!DOM.uploadProgress) return;
    DOM.uploadProgress.style.display = 'none';
}

/**
 * 模拟上传进度
 */
function simulateUploadProgress() {
    let progress = 0;
    const interval = setInterval(() => {
        progress += 5;
        if (!DOM.progressFill || !DOM.progressText) return;
        
        DOM.progressFill.style.width = `${progress}%`;
        DOM.progressText.textContent = `${APP_CONSTANTS.PROGRESS_TEXTS.UPLOADING} ${progress}%`;
        
        if (progress >= 100) {
            clearInterval(interval);
            DOM.progressText.textContent = APP_CONSTANTS.PROGRESS_TEXTS.UPLOAD_COMPLETE;
        }
    }, 100);
}

// ==================== 渲染函数 ====================

/**
 * 主渲染函数
 */
function render() {
    // 根据当前页面显示/隐藏区域
    if (AppState.currentPage === APP_CONSTANTS.PAGE_UPLOAD) {
        DOM.uploadSection?.classList.add('active');
        DOM.chatSection?.classList.remove('active');
    } else {
        DOM.uploadSection?.classList.remove('active');
        DOM.chatSection?.classList.add('active');
    }
    
    // 材料侧边栏可见性
    if (AppState.materialSidebarVisible) {
        DOM.materialSidebar?.classList.add('visible');
        DOM.materialSidebar?.classList.remove('hidden');
    } else {
        DOM.materialSidebar?.classList.add('hidden');
        DOM.materialSidebar?.classList.remove('visible');
    }
    
    // 渲染会话列表
    renderSessionList();
    
    // 渲染聊天消息
    renderChatMessages();
}

/**
 * 渲染会话列表
 */
function renderSessionList() {
    if (!DOM.sessionList) return;
    
    DOM.sessionList.innerHTML = '';
    
    AppState.sessions.forEach(session => {
        const sessionItem = document.createElement('div');
        sessionItem.className = `session-item ${session.active ? 'active' : ''}`;
        sessionItem.dataset.sessionId = session.id;
        
        sessionItem.innerHTML = `
            <i class="fas fa-comment"></i>
            <span>${session.name}</span>
            <div class="session-actions">
                <button class="btn-rename" title="重命名"><i class="fas fa-pencil-alt"></i></button>
                <button class="btn-delete" title="删除"><i class="fas fa-trash"></i></button>
            </div>
        `;
        
        DOM.sessionList.appendChild(sessionItem);
    });
}

/**
 * 渲染聊天消息
 */
function renderChatMessages() {
    if (!DOM.chatMessages) return;
    
    DOM.chatMessages.innerHTML = '';
    
    AppState.chatHistory.forEach(message => {
        const messageEl = document.createElement('div');
        messageEl.className = `message ${message.type}-message`;
        
        const avatarIcon = message.type === APP_CONSTANTS.MESSAGE_TYPE_AI ? 'fa-robot' : 'fa-user';
        const avatarColor = message.type === APP_CONSTANTS.MESSAGE_TYPE_AI ? APP_CONSTANTS.COLORS.AI_AVATAR : APP_CONSTANTS.COLORS.USER_AVATAR;
        
        // 加上markdown格式支持
        // const markdownContent = marked.parse(message.content).replace(/\n/g, '<br>'); 
        // 不要再加<br>了，markdown处理库已经帮我们处理过了
        // 再加的话会显示出问题
        const markdownContent = marked.parse(message.content);

        messageEl.innerHTML = `
            <div class="message-avatar" style="background-color: ${avatarColor};">
                <i class="fas ${avatarIcon}"></i>
            </div>
            <div class="message-content">
                <p>${markdownContent}</p>
                ${message.timestamp ? `<p class="message-time" style="font-size: 0.8rem; color: #999; margin-top: 0.5rem; text-align: right;">${message.timestamp}</p>` : ''}
            </div>
        `;
        
        DOM.chatMessages.appendChild(messageEl);
    });
    
    // 滚动到底部
    if (DOM.chatMessages) {
        DOM.chatMessages.scrollTop = DOM.chatMessages.scrollHeight;
    }
}

/**
 * 添加消息到聊天历史
 * @param {string} type - 消息类型（ai/user）
 * @param {string} content - 消息内容
 */
function addMessage(type, content) {
    const message = {
        id: AppState.chatHistory.length + 1,
        type: type,
        content: content,
        timestamp: new Date().toLocaleTimeString()
    };
    
    AppState.chatHistory.push(message);
    renderChatMessages();
}

// ==================== 工具函数 ====================

/**
 * 格式化文件大小
 * @param {number} bytes - 字节数
 * @returns {string} 格式化后的文件大小
 */
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

/**
 * 初始化应用状态
 */
function initState() {
    console.log('应用状态初始化完成');
    
    // 加载会话列表
    loadSessions();
    
    // 加载报告列表
    loadReports();
}

// ==================== 导出全局对象（用于调试） ====================
window.AppState = AppState;
window.AppConstants = APP_CONSTANTS;
window.AppFunctions = {
    switchToUploadPage,
    switchToChatPage,
    switchToSession,
    toggleMaterialSidebar,
    addMessage
};