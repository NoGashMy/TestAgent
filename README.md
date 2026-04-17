# 智能错题分析助手

基于PRD、TECH_DESIGN和AGENTS文档要求初始化的项目结构。

## 项目概述

这是一个面向中学生的智能错题分析助手，采用Flask + 原生前端技术栈。核心功能包括：多模态错题上传（试卷原卷、答题卡图片、答题情况）、基于Qwen-VL-Max的AI分析、智能对话答疑、结构化报告生成。

## 项目结构

```
smart-error-analysis/
├── app.py                    # Flask主应用（所有后端逻辑）
├── config.py                 # 配置文件（API密钥、路径等）
├── requirements.txt          # Python依赖清单
├── .env.example              # 环境变量示例
├── README.md                 # 项目说明文档
├── static/                   # 静态资源
│   ├── css/
│   │   └── style.css        # 所有样式
│   ├── js/
│   │   └── main.js          # 所有JavaScript逻辑
│   └── uploads/             # 用户上传文件存储
├── templates/               # HTML模板
│   ├── index.html           # 主页面（上传+聊天）
│   └── report.html          # 报告展示页面
├── knowledge/               # 知识库
│   └── math.txt             # 数学知识点（示例）
└── data/                    # 数据存储目录
```

## 快速开始

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 配置环境变量
```bash
cp .env .env
# 编辑 .env 文件，填入您的配置
```

### 3. 运行应用
```bash
python app.py
```

### 4. 访问应用
打开浏览器访问：http://127.0.0.1:5000

## 功能预览

### 主页面 (index.html)
- 文件上传区域：试卷原卷、答题卡图片、答题情况
- 拖拽上传支持
- 文件预览功能
- 进度指示器

### 聊天页面
- AI对话交互
- 材料预览侧边栏
- 会话历史管理

### 报告页面 (report.html)
- 结构化报告展示
- 历史报告列表
- 报告操作功能

## 技术栈

- **后端框架**: Python 3.10 + Flask 2.3.3
- **前端技术**: 原生HTML5 + CSS3 + JavaScript (ES6)
- **AI模型**: 阿里通义千问Qwen-VL-Max API
- **数据库**: SQLite3 (嵌入式数据库)
- **文件存储**: 本地文件系统
- **部署方式**: 单机可执行包

## 开发说明

- 所有后端逻辑集中在 `app.py`
- 所有前端逻辑集中在 `main.js`
- 所有样式集中在 `style.css`
- 配置信息集中在 `config.py`
- 遵循极简扁平化架构原则

## 注意事项

- 这是根据PRD、TECH_DESIGN和AGENTS文档要求初始化的基础项目结构
- 尚未实现业务逻辑代码（AI集成、文件上传处理、数据库操作等）
- 前端界面为静态原型，具备完整的交互逻辑
- 所有数据流和API接口已预留，等待具体实现

## 下一步开发

根据PRD文档，需要实现以下核心功能：
1. 文件上传处理（多文件、格式验证、存储管理）
2. Qwen-VL-Max API集成（多模态分析）
3. SQLite数据库操作（会话存储）
4. 完整的AI对话逻辑
5. 报告生成功能
6. 错误处理和用户体验优化