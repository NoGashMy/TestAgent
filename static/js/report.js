/**
 * 报告页面 - JavaScript文件
 */

// 全局状态
const ReportState = {
    currentReportId: null,
    reportData: null,
    historyReports: []
};

// DOM元素缓存
const ReportDOM = {};

// 初始化报告页面
document.addEventListener('DOMContentLoaded', function() {
    console.log('报告页面初始化');
    
    // 缓存DOM元素
    cacheReportDOMElements();
    
    // 初始化事件监听器
    initReportEventListeners();
    
    // 加载报告数据
    loadReportData();
    
    // 加载历史报告列表
    loadHistoryReports();
});

// 缓存DOM元素
function cacheReportDOMElements() {
    ReportDOM.reportDate = document.getElementById('reportDate');
    ReportDOM.studentName = document.getElementById('studentName');
    ReportDOM.subject = document.getElementById('subject');
    
    ReportDOM.knowledgeAnalysis = document.getElementById('knowledgeAnalysis');
    ReportDOM.errorAnalysis = document.getElementById('errorAnalysis');
    ReportDOM.improvementSuggestions = document.getElementById('improvementSuggestions');
    ReportDOM.conversationSummary = document.getElementById('conversationSummary');
    
    ReportDOM.historyList = document.getElementById('historyList');
    ReportDOM.historyEmpty = document.getElementById('historyEmpty');
    
    ReportDOM.downloadReportBtn = document.getElementById('downloadReportBtn');
    ReportDOM.printReportBtn = document.getElementById('printReportBtn');
    ReportDOM.newAnalysisBtn = document.getElementById('newAnalysisBtn');
    ReportDOM.refreshHistoryBtn = document.getElementById('refreshHistoryBtn');
}

// 初始化事件监听器
function initReportEventListeners() {
    // 下载报告按钮
    ReportDOM.downloadReportBtn.addEventListener('click', handleDownloadReport);
    
    // 打印报告按钮
    ReportDOM.printReportBtn.addEventListener('click', handlePrintReport);
    
    // 新的分析按钮
    ReportDOM.newAnalysisBtn.addEventListener('click', handleNewAnalysis);
    
    // 刷新历史报告按钮
    ReportDOM.refreshHistoryBtn.addEventListener('click', loadHistoryReports);
    
    // 历史报告列表事件委托
    ReportDOM.historyList.addEventListener('click', handleHistoryListClick);
}

// 从URL获取报告ID
function getReportIdFromURL() {
    const urlParams = new URLSearchParams(window.location.search);
    return urlParams.get('reportId');
}

// 加载报告数据
async function loadReportData() {
    const reportId = getReportIdFromURL();
    
    if (!reportId) {
        // 如果没有报告ID，显示默认内容
        showNoReportMessage();
        return;
    }
    
    ReportState.currentReportId = reportId;
    
    try {
        // 获取报告详情
        const response = await fetch(`/get_report/${reportId}`);
        const result = await response.json();
        
        if (result.success) {
            ReportState.reportData = result.data;
            renderReportData();
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('加载报告数据失败:', error);
        showError(`加载报告失败: ${error.message}`);
    }
}

// 渲染报告数据
function renderReportData() {
    if (!ReportState.reportData) return;
    
    const data = ReportState.reportData;
    
    // 更新元信息
    if (data.createdAt) {
        const date = new Date(data.createdAt);
        ReportDOM.reportDate.textContent = date.toLocaleDateString('zh-CN', {
            year: 'numeric',
            month: 'long',
            day: 'numeric'
        });
    }
    
    // 更新报告内容
    if (data.knowledgeAnalysis && data.knowledgeAnalysis !== '待分析') {
        ReportDOM.knowledgeAnalysis.innerHTML = `<p>${formatReportContent(data.knowledgeAnalysis)}</p>`;
    }
    
    if (data.errorAnalysis && data.errorAnalysis !== '待分析') {
        ReportDOM.errorAnalysis.innerHTML = `<p>${formatReportContent(data.errorAnalysis)}</p>`;
    }
    
    if (data.improvementSuggestions && data.improvementSuggestions !== '待分析') {
        ReportDOM.improvementSuggestions.innerHTML = `<p>${formatReportContent(data.improvementSuggestions)}</p>`;
    }
    
    if (data.conversationSummary) {
        ReportDOM.conversationSummary.innerHTML = `<p>${formatReportContent(data.conversationSummary)}</p>`;
    }
}

// 格式化报告内容
function formatReportContent(content) {
    if (!content) return '';

    // 加上markdown格式支持
    // 不得不说AI把这个格式化抽象出来太棒了
    const markdownContent = marked.parse(content); 
    
    return markdownContent;
    // 将换行符转换为HTML换行
    // return markdownContent.replace(/\n/g, '<br>')
    //                 .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    //                 .replace(/\*(.*?)\*/g, '<em>$1</em>');
}

// 加载历史报告列表
async function loadHistoryReports() {
    try {
        const response = await fetch('/get_reports');
        const result = await response.json();
        
        if (result.success) {
            ReportState.historyReports = result.data;
            renderHistoryReports();
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('加载历史报告失败:', error);
        showError(`加载历史报告失败: ${error.message}`);
    }
}

// 渲染历史报告列表
function renderHistoryReports() {
    if (!ReportState.historyReports || ReportState.historyReports.length === 0) {
        ReportDOM.historyList.style.display = 'none';
        ReportDOM.historyEmpty.style.display = 'block';
        return;
    }
    
    ReportDOM.historyList.style.display = 'block';
    ReportDOM.historyEmpty.style.display = 'none';
    
    ReportDOM.historyList.innerHTML = '';
    
    ReportState.historyReports.forEach(report => {
        const reportItem = document.createElement('div');
        reportItem.className = 'history-item';
        reportItem.dataset.reportId = report.id;
        
        const date = new Date(report.createdAt);
        const formattedDate = date.toLocaleDateString('zh-CN', {
            month: 'short',
            day: 'numeric'
        });
        
        reportItem.innerHTML = `
            <div class="history-preview">
                <h4>${report.sessionName || '错题分析报告'}</h4>
                <p>${formattedDate}</p>
                <span class="subject-tag">数学</span>
            </div>
            <button class="btn-delete" title="删除报告">
                <i class="fas fa-trash"></i>
            </button>
        `;
        
        ReportDOM.historyList.appendChild(reportItem);
    });
}

// 事件处理函数
function handleDownloadReport() {
    if (!ReportState.reportData) {
        alert('没有可下载的报告');
        return;
    }
    
    try {
        // 创建报告文本
        const reportText = `错题分析报告
========================

生成时间: ${ReportDOM.reportDate.textContent}
学生: ${ReportDOM.studentName.textContent}
学科: ${ReportDOM.subject.textContent}

知识点分析
----------
${ReportState.reportData.knowledgeAnalysis || '无数据'}

错因分析
--------
${ReportState.reportData.errorAnalysis || '无数据'}

改进建议
--------
${ReportState.reportData.improvementSuggestions || '无数据'}

对话摘要
--------
${ReportState.reportData.conversationSummary || '无数据'}

© 2026 智能错题分析助手`;
        
        // 创建Blob对象并下载
        const blob = new Blob([reportText], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `错题分析报告_${new Date().toISOString().split('T')[0]}.txt`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
        
        alert('报告下载成功！');
    } catch (error) {
        console.error('下载报告失败:', error);
        alert('下载报告失败，请重试');
    }
}

function handlePrintReport() {
    window.print();
}

function handleNewAnalysis() {
    window.location.href = '/';
}

function handleHistoryListClick(e) {
    const historyItem = e.target.closest('.history-item');
    if (!historyItem) return;
    
    const reportId = historyItem.dataset.reportId;
    if (!reportId) return;
    
    // 如果是删除按钮
    if (e.target.closest('.btn-delete')) {
        if (confirm('确定要删除这个报告吗？')) {
            deleteReport(reportId);
        }
    } else {
        // 原先的设计是点那个跳转按钮才能跳转，很不符合直觉
        // 现在改成只要点击这个块，就能跳转到该报告
        window.location.href = `/report?reportId=${reportId}`;
    }
}

// 删除报告
async function deleteReport(reportId) {
    try {
        // 调用后端API删除报告
        const response = await fetch(`/delete_report/${reportId}`, {
            method: 'DELETE'
        });
        
        const result = await response.json();
        
        if (result.success) {
            // 从状态中移除报告
            ReportState.historyReports = ReportState.historyReports.filter(r => r.id !== reportId);
            renderHistoryReports();
            
            // 如果删除的是当前查看的报告，重定向到首页
            if (reportId === ReportState.currentReportId) {
                alert('报告删除成功，正在返回首页...');
                window.location.href = '/';
            } else {
                alert('报告删除成功');
            }
        } else {
            throw new Error(result.message);
        }
    } catch (error) {
        console.error('删除报告失败:', error);
        alert(`删除报告失败: ${error.message}`);
    }
}

// 显示错误信息
function showError(message) {
    const errorDiv = document.createElement('div');
    errorDiv.className = 'error-message';
    errorDiv.style.cssText = `
        background-color: #ffebee;
        color: #c62828;
        padding: 1rem;
        border-radius: 6px;
        margin: 1rem 0;
        border-left: 4px solid #c62828;
    `;
    errorDiv.innerHTML = `<p><i class="fas fa-exclamation-circle"></i> ${message}</p>`;
    
    const reportMeta = document.querySelector('.report-meta');
    if (reportMeta) {
        reportMeta.parentNode.insertBefore(errorDiv, reportMeta.nextSibling);
    }
}

// 显示无报告信息
function showNoReportMessage() {
    const noReportDiv = document.createElement('div');
    noReportDiv.className = 'no-report-message';
    noReportDiv.style.cssText = `
        text-align: center;
        padding: 3rem;
        color: #666;
    `;
    noReportDiv.innerHTML = `
        <i class="fas fa-file-alt" style="font-size: 4rem; color: #ccc; margin-bottom: 1rem;"></i>
        <h3>暂无报告</h3>
        <p>请先上传错题材料并生成分析报告。</p>
        <button class="btn-primary" id="goToUploadBtn" style="margin-top: 1rem;">
            <i class="fas fa-upload"></i> 上传错题
        </button>
    `;
    
    const reportSections = document.querySelector('.report-sections');
    if (reportSections) {
        reportSections.innerHTML = '';
        reportSections.appendChild(noReportDiv);
        
        // 添加事件监听器
        document.getElementById('goToUploadBtn').addEventListener('click', () => {
            window.location.href = '/';
        });
    }
}

// 导出全局对象（用于调试）
window.ReportState = ReportState;
window.ReportFunctions = {
    loadReportData,
    loadHistoryReports,
    renderReportData
};