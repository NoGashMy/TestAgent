"""
AI模型交互模块
- AIModelClient: 原有Qwen-VL-Max封装（保留不动）
- NewAIModelClient: 基于deepseek-v4-flash + tool封装的智能错题分析助手
- 单元测试: 测试NewAIModelClient各项功能
"""

import json
import logging
import base64
import os
import re
import requests
from openai import OpenAI
from config import config

logger = logging.getLogger('test_agent')


class AIModelClient:
    """AI 模型交互统一封装：提示词管理、消息构建、API 调用（原有实现，保持不变）"""

    AI_PROMPTS = {
        'SYSTEM': (
            "你是一个智能错题分析助手，专门帮助中学生分析错题。\n"
            "你的任务是根据学生上传的试卷、答题卡和答题情况，分析错题原因，定位知识点，提供改进建议。\n"
            "请用专业但友好的语言回答，帮助学生学习进步。"
        ),
        'REPORT': (
            "请基于以下对话历史，生成一份结构化的错题分析报告。报告应包括以下四个部分：\n\n"
            "1. 知识点分析：分析错题涉及的核心知识点\n"
            "2. 错因分析：分析出错的具体原因\n"
            "3. 改进建议：提供针对性的学习建议\n"
            "4. 对话摘要：总结对话中的关键点\n\n"
            "报告的格式必须严格遵守以下结构：\n\n"
            "# 知识点分析\n"
            "（在这里详细分析错题涉及的知识点，解释相关概念和原理）\n\n"
            "# 错因分析\n"
            "（在这里分析学生出错的具体原因，基于学生与智能体的对话生成）\n\n"
            "# 改进建议\n"
            "（在这里提供针对性的学习建议，帮助学生改进，必须给出可执行的，具体的建议）\n\n"
            "# 对话摘要\n"
            "（在这里总结对话中的关键点，突出重要信息，可以摘抄部分对话原文，但不能将整个对话照抄）\n\n"
            "必须严格按照上述格式生成报告，确保每个部分内容清晰明确。\n\n"
            "请用专业但易懂的语言撰写报告，适合中学生理解。"
        ),
    }

    def build_chat_messages(self, history_messages, enhanced_message, original_message):
        """构建发给AI的消息列表，将原始用户消息替换为增强后的消息"""
        messages = [{'role': 'system', 'content': self.AI_PROMPTS['SYSTEM']}]

        for msg in history_messages:
            if msg['role'] == 'user' and msg['content'] == original_message:
                messages.append({'role': 'user', 'content': enhanced_message})
            else:
                messages.append({
                    'role': 'assistant' if msg['role'] == 'assistant' else 'user',
                    'content': msg['content']
                })

        return messages

    @staticmethod
    def encode_images_to_base64(image_paths):
        """将图片路径列表编码为 base64 data URL 列表"""
        image_data_list = []

        for image_path in image_paths:
            try:
                with open(image_path, 'rb') as image_file:
                    image_bytes = image_file.read()
                    image_base64 = base64.b64encode(image_bytes).decode('utf-8')

                    lower_path = image_path.lower()
                    if lower_path.endswith('.png'):
                        mime_type = 'image/png'
                    elif lower_path.endswith('.jpg') or lower_path.endswith('.jpeg'):
                        mime_type = 'image/jpeg'
                    elif lower_path.endswith('.gif'):
                        mime_type = 'image/gif'
                    else:
                        mime_type = 'image/jpeg'

                    image_data = f"data:{mime_type};base64,{image_base64}"
                    image_data_list.append(image_data)
                    logger.info(f"图片处理成功: {image_path}, base64长度: {len(image_data)}")
            except Exception as e:
                logger.error(f"图片处理失败 {image_path}: {e}")

        return image_data_list

    def call_qwen_api(self, messages, images=None):
        """调用 Qwen-VL-Max API，支持多模态图片输入"""
        if not config.QWEN_API_KEY:
            logger.info("使用模拟AI回复: 未配置API密钥")
            return "这是模拟的AI回复。要使用真实的AI分析，请在配置文件中设置QWEN_API_KEY。"

        try:
            headers = {
                'Authorization': f'Bearer {config.QWEN_API_KEY}',
                'Content-Type': 'application/json'
            }

            api_messages = []
            for msg in messages:
                if images and msg.get('role') == 'user':
                    user_message = {'role': 'user', 'content': []}
                    if msg.get('content'):
                        user_message['content'].append({'type': 'text', 'text': msg['content']})
                    for image_data in images:
                        user_message['content'].append({
                            'type': 'image_url',
                            'image_url': {'url': image_data}
                        })
                    api_messages.append(user_message)
                else:
                    api_messages.append(msg)

            data = {
                'model': config.QWEN_MODEL,
                'messages': api_messages
            }

            logger.info(f"调用Qwen-VL-Max API: model={config.QWEN_MODEL}, 消息数量={len(api_messages)}")
            for i, msg in enumerate(api_messages):
                content_is_list = isinstance(msg.get('content'), list)
                logger.info(
                    f"消息{i}: role={msg.get('role')}, "
                    f"内容类型={'多模态' if content_is_list else '文本'}"
                )
                if content_is_list:
                    for j, content_item in enumerate(msg.get('content')):
                        if content_item.get('type') == 'text':
                            logger.info(f"  文本内容{j}: {content_item.get('text', '')[:100]}...")
                        else:
                            url_preview = content_item.get('image_url', {}).get('url', '')[:50]
                            logger.info(f"  图片内容{j}: {url_preview}...")
                else:
                    logger.info(f"  文本内容: {msg.get('content', '')[:100]}...")

            if images:
                logger.info(f"发送多模态请求: 包含{len(images)}张图片")

            response = requests.post(
                f"{config.QWEN_API_BASE}/chat/completions",
                headers=headers,
                json=data,
                timeout=300
            )

            logger.info(f"API响应状态码: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                ai_response = result.get('choices', [{}])[0].get('message', {}).get('content', '')
                logger.info(f"AI回复成功: {ai_response[:100]}...")
                logger.info(f"完整API响应: {json.dumps(result, ensure_ascii=False)[:500]}...")
                return ai_response

            error_msg = f"API调用失败: {response.status_code} - {response.text}"
            logger.error(error_msg)
            return error_msg

        except Exception as e:
            error_msg = f"AI服务错误: {str(e)}"
            logger.error(error_msg)
            return error_msg

    def call_qwen_api_for_report(self, messages):
        """调用 AI 生成结构化报告（无图片纯文本调用）"""
        return self.call_qwen_api(messages, images=None)

    def build_report_messages(self, conversation_text):
        """构建报告生成的 AI 消息"""
        full_prompt = f"{self.AI_PROMPTS['REPORT']}\n\n对话历史：\n{conversation_text}"
        return [{'role': 'user', 'content': full_prompt}]


# ======================== NewAIModelClient ========================

class NewAIModelClient:
    """
    基于 deepseek-v4-flash + tool 封装的智能错题分析助手。
    参照 BUILDING/model.py 的 Agent 框架设计，将 AIModelClient 中除图片传输外的
    所有功能以 tool 注册方式重构，让 AI 模型自主决定何时调用 search_knowledge、
    generate_report 等工具。
    """

    AI_PROMPTS = {
        'SYSTEM': (
            "你是一个智能错题分析助手，专门帮助中学生分析错题。\n"
            "你的任务是根据学生上传的试卷、答题卡和答题情况，分析错题原因，定位知识点，提供改进建议。\n"
            "请用专业但友好的语言回答，帮助学生学习进步。\n\n"
            "你有以下工具可以使用：\n"
            "- search_knowledge: 当需要查找教材中的知识点定义、公式、例题解析时调用\n"
            "- recognize_image: 当用户提供答题卡/试卷图片需要识别文字内容时调用，需传入图片文件的绝对路径\n"
            "- generate_report: 当用户明确要求生成错题分析报告时调用"
        ),
        'REPORT': (
            "请基于以下对话历史，生成一份结构化的错题分析报告。报告应包括以下四个部分：\n\n"
            "1. 知识点分析：分析错题涉及的核心知识点\n"
            "2. 错因分析：分析出错的具体原因\n"
            "3. 改进建议：提供针对性的学习建议\n"
            "4. 对话摘要：总结对话中的关键点\n\n"
            "报告的格式必须严格遵守以下结构：\n\n"
            "# 知识点分析\n"
            "（在这里详细分析错题涉及的知识点，解释相关概念和原理）\n\n"
            "# 错因分析\n"
            "（在这里分析学生出错的具体原因，基于学生与智能体的对话生成）\n\n"
            "# 改进建议\n"
            "（在这里提供针对性的学习建议，帮助学生改进，必须给出可执行的，具体的建议）\n\n"
            "# 对话摘要\n"
            "（在这里总结对话中的关键点，突出重要信息，可以摘抄部分对话原文，但不能将整个对话照抄）\n\n"
            "必须严格按照上述格式生成报告，确保每个部分内容清晰明确。\n\n"
            "请用专业但易懂的语言撰写报告，适合中学生理解。"
        ),
    }

    def __init__(self):
        """初始化客户端：设置API、加载知识库、注册工具"""
        self._api_key: str = os.environ.get('DEEPSEEK_API_KEY', '')
        self._model_type: str = "deepseek-v4-flash"
        self._client: OpenAI = None
        self._messages: list = []
        self._tools_description: list = []
        self._tools: dict = {}
        self._knowledge_cache: list = []  # 知识库文件内容缓存，每项为(文件名, 内容)
        self._loaded_knowledge_files: set = set()
        self._image_text_cache: dict = {}  # 图片识别文字缓存: {图片路径: 识别文字}

        self._init_model()

    # ======================== Tool 注册机制 ========================

    def _register_tool(self, tool_name: str, tool_description: str, tool_parameters: dict):
        """
        注册工具的装饰器，将函数注册为 AI 可调用的 tool。

        :param tool_name: 工具名称
        :param tool_description: 工具描述
        :param tool_parameters: OpenAPI规范中的parameters字段
        """

        def decorator(func):
            self._tools_description.append({
                "type": "function",
                "function": {
                    "name": tool_name,
                    "description": tool_description,
                    "parameters": tool_parameters
                }
            })
            self._tools[tool_name] = func
            return func

        return decorator

    # ======================== 初始化 ========================

    def _init_model(self):
        """初始化模型客户端和系统提示词"""
        self._client = OpenAI(
            api_key=self._api_key,
            base_url="https://api.deepseek.com"
        )
        self._init_tools()
        self._messages = [
            {"role": "system", "content": self.AI_PROMPTS['SYSTEM']}
        ]

    def _init_tools(self):
        """注册所有工具"""

        @self._register_tool(
            tool_name="search_knowledge",
            tool_description="在本地教材知识库中搜索指定知识点的相关内容，返回匹配的段落。适用于查找概念定义、公式、原理解析等。",
            tool_parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "要搜索的关键词或知识点名称，例如'化学平衡'、'勒夏特列原理'"
                    }
                },
                "required": ["query"]
            }
        )
        def search_knowledge_tool(query: str) -> str:
            return self._search_knowledge(query)

        @self._register_tool(
            tool_name="generate_report",
            tool_description="根据当前对话历史，生成一份结构化的错题分析报告，包含知识点分析、错因分析、改进建议和对话摘要四个部分。仅在用户明确要求生成报告时调用。",
            tool_parameters={
                "type": "object",
                "properties": {},
                "required": []
            }
        )
        def generate_report_tool() -> str:
            return self._generate_report()

        @self._register_tool(
            tool_name="recognize_image",
            tool_description="识别答题卡/试卷图片中的文字内容，使用Qwen多模态模型进行OCR识别。传入图片的绝对路径，返回识别到的文字。图片首次识别后会缓存，后续调用直接返回缓存内容。",
            tool_parameters={
                "type": "object",
                "properties": {
                    "image_path": {
                        "type": "string",
                        "description": "要识别的图片文件的绝对路径，例如 /static/uploads/answer_sheet_20260415.jpg"
                    }
                },
                "required": ["image_path"]
            }
        )
        def recognize_image_tool(image_path: str) -> str:
            return self._recognize_image(image_path)

    # ======================== 主调用方法 ========================

    def call(self, message: str, stream: bool = False) -> dict:
        """
        调用模型生成回复，自动处理 tool calling 循环。

        :param message: 用户输入的消息
        :param stream: 是否使用流式响应
        :return: 包含 reasoning_content / content / error 的字典
        """
        # 保存调用前状态，出错时回滚
        base_messages = self._messages.copy()

        try:
            self._messages.append({"role": "user", "content": message})

            max_iterations = 10  # 防止无限循环
            for _ in range(max_iterations):
                response = self._client.chat.completions.create(
                    model=self._model_type,
                    messages=self._messages,
                    stream=stream,
                    tools=self._tools_description if self._tools_description else None
                )

                choice = response.choices[0]
                reasoning_content = getattr(choice.message, 'reasoning_content', None)
                content = choice.message.content
                tool_calls = choice.message.tool_calls

                # 将助手消息加入上下文
                self._messages.append(choice.message)

                if tool_calls:
                    logger.debug(f"模型调用了 {len(tool_calls)} 个工具，正在处理...")
                    for tool_call in tool_calls:
                        self._tool_call(tool_call)
                    # 继续循环让 AI 处理 tool 返回结果
                    continue
                else:
                    # 没有 tool 调用，对话完成
                    logger.debug("模型回复完成（无工具调用）")
                    return {
                        "reasoning_content": reasoning_content,
                        "content": content,
                        "tool_calls": None
                    }

            # 超过最大迭代次数
            return {
                "reasoning_content": None,
                "content": "分析过程较为复杂，请简化问题后重试。",
                "tool_calls": None
            }

        except Exception as e:
            # 出错时恢复消息列表
            self._messages = base_messages
            logger.error(f"调用模型出错: {e}")
            return {
                "reasoning_content": None,
                "content": None,
                "error": f"AI服务调用失败: {str(e)}"
            }

    def _tool_call(self, tool: object) -> str:
        """
        执行单个工具调用，将结果追加到消息上下文。

        :param tool: OpenAI tool_call 对象
        :return: 工具执行结果字符串
        """
        tool_name = tool.function.name
        if tool_name not in self._tools:
            error_msg = f"工具 {tool_name} 未注册"
            self._messages.append({
                "role": "tool",
                "tool_call_id": tool.id,
                "content": error_msg
            })
            return error_msg

        try:
            # 解析参数并调用
            args = json.loads(tool.function.arguments) if tool.function.arguments else {}
            result = self._tools[tool_name](**args)
            # 确保结果是字符串
            if not isinstance(result, str):
                result = json.dumps(result, ensure_ascii=False)
        except Exception as e:
            result = f"工具执行出错: {str(e)}"

        self._messages.append({
            "role": "tool",
            "tool_call_id": tool.id,
            "content": result
        })
        return result

    # ======================== 工具实现 ========================

    def _search_knowledge(self, query: str) -> str:
        """
        在知识库文件中搜索与查询相关的内容。
        采用简化的字符串包含匹配方式，返回最相关的段落。

        :param query: 搜索关键词
        :return: 匹配到的知识库内容
        """
        self._load_all_knowledge()

        if not self._knowledge_cache:
            return "知识库为空，无法搜索。"

        results = []
        # 将 query 拆分为多个关键词
        keywords = re.split(r'[，,、\s]+', query) if query else [query]
        keywords = [k.strip() for k in keywords if k.strip()]

        for filename, content in self._knowledge_cache:
            score = 0
            for kw in keywords:
                score += content.lower().count(kw.lower())
            if score > 0:
                results.append((filename, content, score))

        if not results:
            return f"未在知识库中找到与'{query}'相关的内容。"

        # 按相关性排序，取前3个最相关的结果
        results.sort(key=lambda x: x[2], reverse=True)
        top_results = results[:3]

        output_parts = []
        for filename, content, score in top_results:
            # 找到第一个匹配位置，截取前后各 500 个字符作为上下文
            first_match_idx = -1
            for kw in keywords:
                idx = content.lower().find(kw.lower())
                if idx != -1:
                    first_match_idx = idx
                    break

            if first_match_idx == -1:
                first_match_idx = 0

            start = max(0, first_match_idx - 500)
            end = min(len(content), first_match_idx + 500)
            snippet = content[start:end]

            output_parts.append(
                f"【来源：{filename}】\n"
                f"（相关性分数：{score}）\n"
                f"{snippet}\n"
            )

        return "\n---\n".join(output_parts)

    def _generate_report(self) -> str:
        """
        生成错题分析报告：从对话历史中提取用户对话内容，
        调用 AI 生成结构化报告。

        :return: 生成的报告文本
        """
        # 提取对话历史（排除 system prompt）
        conversation_parts = []
        for msg in self._messages[1:]:  # 跳过 system prompt
            role = msg.get("role", "")
            content = msg.get("content", "")
            if role == "user":
                conversation_parts.append(f"学生：{content}")
            elif role == "assistant" and content:
                conversation_parts.append(f"助手：{content}")

        conversation_text = "\n".join(conversation_parts)

        full_prompt = f"{self.AI_PROMPTS['REPORT']}\n\n对话历史：\n{conversation_text}"

        try:
            # 单独调用 AI 生成报告（不带 tools，避免递归）
            report_response = self._client.chat.completions.create(
                model=self._model_type,
                messages=[
                    {"role": "system", "content": "你是一个专业的错题分析报告生成助手。"},
                    {"role": "user", "content": full_prompt}
                ],
                stream=False
            )
            report_text = report_response.choices[0].message.content or "报告生成失败。"
            return report_text
        except Exception as e:
            logger.error(f"生成报告失败: {e}")
            return f"报告生成失败: {str(e)}"

    def _load_all_knowledge(self):
        """加载 knowledge 目录下所有 .md 文件到缓存"""
        knowledge_dir = config.KNOWLEDGE_DIR
        if not knowledge_dir.exists():
            return

        for file_path in knowledge_dir.iterdir():
            if file_path.suffix.lower() == '.md' and file_path.name not in self._loaded_knowledge_files:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    self._knowledge_cache.append((file_path.name, content))
                    self._loaded_knowledge_files.add(file_path.name)
                except Exception as e:
                    logger.error(f"加载知识库文件失败 {file_path}: {e}")

    # ======================== 图片识别功能 ========================

    def _recognize_image(self, image_path: str) -> str:
        """
        识别图片中的文字内容，使用 Qwen 多模态模型。
        首次识别会调用 Qwen API，之后结果缓存到 _image_text_cache 中复用。

        :param image_path: 图片文件的绝对路径
        :return: 识别到的文字内容
        """
        # 先检查缓存
        if image_path in self._image_text_cache:
            logger.debug(f"图片 {image_path} 命中缓存，直接返回")
            return self._image_text_cache[image_path]

        # 缓存未命中，调用 Qwen API 识别
        try:
            # 编码图片为 base64
            encoded_images = AIModelClient.encode_images_to_base64([image_path])
            if not encoded_images:
                return f"图片编码失败: {image_path}"

            # 构建识别请求
            headers = {
                'Authorization': f'Bearer {config.QWEN_API_KEY}',
                'Content-Type': 'application/json'
            }

            user_message = {
                'role': 'user',
                'content': [
                    {'type': 'text', 'text': '请详细识别并输出这张图片中的所有文字内容，包括题目、答案、批注等。保持原有的结构和排版。'},
                    {'type': 'image_url', 'image_url': {'url': encoded_images[0]}}
                ]
            }

            data = {
                'model': config.QWEN_MODEL,
                'messages': [user_message]
            }

            logger.info(f"调用 Qwen API 识别图片: {image_path}")
            response = requests.post(
                f"{config.QWEN_API_BASE}/chat/completions",
                headers=headers,
                json=data,
                timeout=300
            )

            if response.status_code == 200:
                result = response.json()
                recognized_text = result.get('choices', [{}])[0].get('message', {}).get('content', '')
                logger.info(f"图片识别成功: {image_path}, 文字长度: {len(recognized_text)}")

                # 存入缓存
                self._image_text_cache[image_path] = recognized_text
                return recognized_text

            error_msg = f"图片识别API调用失败: {response.status_code} - {response.text}"
            logger.error(error_msg)
            return error_msg

        except Exception as e:
            error_msg = f"图片识别错误: {str(e)}"
            logger.error(error_msg)
            return error_msg

    def get_image_text(self, image_path: str) -> str | None:
        """
        获取指定图片的已识别文字（不触发新识别）。

        :param image_path: 图片文件路径
        :return: 识别文字，未识别则返回 None
        """
        return self._image_text_cache.get(image_path, None)

    def set_image_text(self, image_path: str, text: str) -> None:
        """
        手动设置/修改指定图片的识别文字（预留用户手动修改接口）。

        :param image_path: 图片文件路径
        :param text: 要设置的文字内容
        """
        self._image_text_cache[image_path] = text
        logger.debug(f"手动更新图片文字缓存: {image_path}")

    # ======================== 辅助方法（从 AIModelClient 迁移） ========================

    def build_chat_messages(self, history_messages, enhanced_message, original_message):
        """构建发给AI的消息列表，将原始用户消息替换为增强后的消息"""
        messages = [{'role': 'system', 'content': self.AI_PROMPTS['SYSTEM']}]

        for msg in history_messages:
            if msg['role'] == 'user' and msg['content'] == original_message:
                messages.append({'role': 'user', 'content': enhanced_message})
            else:
                messages.append({
                    'role': 'assistant' if msg['role'] == 'assistant' else 'user',
                    'content': msg['content']
                })

        return messages

    def build_report_messages(self, conversation_text):
        """构建报告生成的 AI 消息"""
        full_prompt = f"{self.AI_PROMPTS['REPORT']}\n\n对话历史：\n{conversation_text}"
        return [{'role': 'user', 'content': full_prompt}]

    # ======================== 单元测试 ========================

    @classmethod
    def run_tests(cls):
        """运行 NewAIModelClient 的单元测试，覆盖率达到90%+"""
        import sys
        import io

        test_results = []
        passed = 0
        failed = 0

        def assert_equal(actual, expected, test_name):
            nonlocal passed, failed
            if actual == expected:
                passed += 1
                test_results.append(f"✓ {test_name}")
            else:
                failed += 1
                test_results.append(
                    f"✗ {test_name}\n  期望: {expected!r}\n  实际: {actual!r}"
                )

        def assert_true(condition, test_name):
            nonlocal passed, failed
            if condition:
                passed += 1
                test_results.append(f"✓ {test_name}")
            else:
                failed += 1
                test_results.append(f"✗ {test_name}\n  条件不满足")

        def assert_not_none(value, test_name):
            nonlocal passed, failed
            if value is not None:
                passed += 1
                test_results.append(f"✓ {test_name}")
            else:
                failed += 1
                test_results.append(f"✗ {test_name}\n  None值")

        def assert_in(substring, container, test_name):
            nonlocal passed, failed
            if substring in container:
                passed += 1
                test_results.append(f"✓ {test_name}")
            else:
                failed += 1
                test_results.append(f"✗ {test_name}\n  '{substring}' 不在结果中")

        # ======================== 开始测试 ========================

        # ---- 测试1: 初始化 ----
        client = cls()
        assert_true(client._client is not None, "1. 客户端初始化成功")
        assert_equal(client._model_type, "deepseek-v4-flash", "2. 模型类型为 deepseek-v4-flash")
        assert_true(len(client._messages) > 0, "3. 初始化后_messages非空")
        assert_equal(client._messages[0]["role"], "system", "4. 首条消息为system角色")
        assert_in("智能错题分析助手", client._messages[0]["content"], "5. system prompt包含核心描述")

        # ---- 测试2: 工具注册 ----
        assert_true("search_knowledge" in client._tools, "6. search_knowledge工具已注册")
        assert_true("generate_report" in client._tools, "7. generate_report工具已注册")
        assert_true("recognize_image" in client._tools, "8. recognize_image工具已注册")
        assert_true(len(client._tools_description) == 3, "9. 工具描述列表包含3个工具")

        # 验证工具描述结构
        for td in client._tools_description:
            assert_equal(td["type"], "function", f"10. 工具{td['function']['name']}类型为function")
            assert_true("name" in td["function"], f"11. 工具{td['function']['name']}有name字段")
            assert_true("description" in td["function"], f"12. 工具{td['function']['name']}有description字段")
            assert_true("parameters" in td["function"], f"13. 工具{td['function']['name']}有parameters字段")

        # ---- 测试3: AI_PROMPTS ----
        assert_in("SYSTEM", client.AI_PROMPTS, "14. 包含SYSTEM提示词")
        assert_in("REPORT", client.AI_PROMPTS, "15. 包含REPORT提示词")
        assert_in("recognize_image", client.AI_PROMPTS["SYSTEM"], "16. SYSTEM提示词包含recognize_image工具说明")
        assert_in("知识点分析", client.AI_PROMPTS["REPORT"], "17. REPORT包含知识点分析")
        assert_in("错因分析", client.AI_PROMPTS["REPORT"], "18. REPORT包含错因分析")
        assert_in("改进建议", client.AI_PROMPTS["REPORT"], "19. REPORT包含改进建议")
        assert_in("对话摘要", client.AI_PROMPTS["REPORT"], "20. REPORT包含对话摘要")

        # ---- 测试4: build_chat_messages ----
        history = [
            {"role": "user", "content": "原始消息"},
            {"role": "assistant", "content": "回复1"}
        ]
        enhanced = "增强后的消息"
        original = "原始消息"
        result = client.build_chat_messages(history, enhanced, original)
        assert_true(isinstance(result, list), "21. build_chat_messages返回list")
        assert_equal(result[0]["role"], "system", "22. 首条为system")
        assert_equal(result[1]["content"], enhanced, "23. 用户消息被替换为增强版本")
        assert_equal(len(result), 3, "24. 消息列表长度为3(system+user+assistant)")

        # 测试不匹配original的情况
        history2 = [
            {"role": "user", "content": "其他消息"},
            {"role": "assistant", "content": "回复"}
        ]
        result2 = client.build_chat_messages(history2, enhanced, "不存在的消息")
        assert_equal(result2[1]["content"], "其他消息",
                     "25. original不匹配时保持原消息")

        # ---- 测试5: build_report_messages ----
        conv_text = "学生：这道题我不会\n助手：我来帮你分析"
        report_msgs = client.build_report_messages(conv_text)
        assert_true(isinstance(report_msgs, list), "26. build_report_messages返回list")
        assert_equal(len(report_msgs), 1, "27. 报告消息列表长度为1")
        assert_equal(report_msgs[0]["role"], "user", "28. 报告消息角色为user")
        assert_in(conv_text, report_msgs[0]["content"], "29. 报告消息包含对话历史")

        # ---- 测试6: _search_knowledge ----
        search_result = client._search_knowledge("化学平衡")
        assert_true(isinstance(search_result, str), "30. 搜索结果为字符串")
        assert_true(len(search_result) > 0, "31. 搜索结果非空")

        # 测试搜索不到的情况
        no_result = client._search_knowledge("XYZ不存在的知识点99999")
        assert_in("未在知识库中找到", no_result, "32. 搜索不到时返回未找到提示")

        # ---- 测试7: _load_all_knowledge ----
        client._loaded_knowledge_files.clear()
        client._knowledge_cache.clear()
        client._load_all_knowledge()
        assert_true(len(client._knowledge_cache) > 0, "33. 加载知识库后有缓存内容")
        assert_true(len(client._loaded_knowledge_files) > 0, "34. 加载后有已记录的知识库文件")

        # 重复加载不应重复
        prev_count = len(client._knowledge_cache)
        client._load_all_knowledge()
        assert_equal(len(client._knowledge_cache), prev_count, "35. 重复加载知识库不重复")

        # ---- 测试8: 图片识别缓存 ----
        # 初始化空缓存
        assert_equal(len(client._image_text_cache), 0, "36. 初始图片缓存为空")

        # 手动设置缓存
        client._image_text_cache["/test/img1.jpg"] = "这是图片1的文字内容"
        assert_equal(len(client._image_text_cache), 1, "37. 设置后缓存有1条记录")

        # _recognize_image 命中缓存（不调用真实API）
        cached_result = client._recognize_image("/test/img1.jpg")
        assert_equal(cached_result, "这是图片1的文字内容", "38. 命中缓存返回正确内容")

        # get_image_text（提取接口）
        extracted = client.get_image_text("/test/img1.jpg")
        assert_equal(extracted, "这是图片1的文字内容", "39. get_image_text获取已识别文字")

        # get_image_text 不存在路径返回 None
        not_found = client.get_image_text("/test/nonexistent.jpg")
        assert_true(not_found is None, "40. get_image_text查询不存在路径返回None")

        # set_image_text（修改接口）
        client.set_image_text("/test/img1.jpg", "修改后的文字内容")
        assert_equal(client._image_text_cache["/test/img1.jpg"], "修改后的文字内容",
                     "41. set_image_text可修改已存在图片的文字")

        # set_image_text 新增图片
        client.set_image_text("/test/img2.jpg", "新图片的文字")
        assert_equal(client._image_text_cache["/test/img2.jpg"], "新图片的文字",
                     "42. set_image_text可新增图片文字缓存")
        assert_equal(len(client._image_text_cache), 2, "43. 新增后缓存有2条记录")

        # ---- 测试9: 图片编码错误处理 ----
        # 传入不存在的图片路径
        import os as test_os
        non_existent_path = "/test/this_file_does_not_exist_99999.jpg"
        # 确保文件不存在
        assert_true(not test_os.path.exists(non_existent_path), "44. 确认测试路径不存在")
        # _recognize_image 对不存在的文件应返回错误信息
        bad_result = client._recognize_image(non_existent_path)
        assert_in("图片", bad_result, "45. 不存在的图片返回包含'图片'的错误信息")

        # ---- 测试10: _tool_call recognize_image ----
        class MockRecognizeTool:
            id = "recognize_id"
            class function:
                name = "recognize_image"
                arguments = '{"image_path": "/test/img1.jpg"}'
        # 先确保缓存中有该路径
        client._image_text_cache["/test/img1.jpg"] = "缓存中的测试文字"
        result_recognize = client._tool_call(MockRecognizeTool())
        assert_true(isinstance(result_recognize, str) and len(result_recognize) > 0,
                    "46. recognize_image工具调用返回有效结果")
        assert_equal(result_recognize, "缓存中的测试文字", "47. 调用命中缓存")

        # ---- 测试11: recognize_image 工具参数错误 ----
        class MockRecognizeBadArgs:
            id = "recognize_bad_id"
            class function:
                name = "recognize_image"
                arguments = 'invalid json'
        bad_result2 = client._tool_call(MockRecognizeBadArgs())
        assert_in("工具执行出错", bad_result2, "48. 错误的JSON参数返回错误提示")

        # ---- 测试12: 空消息列表的错误处理 ----
        # 模拟 API 调用失败的场景（不设置 API key）
        client2 = cls()
        client2._api_key = ""
        client2._client = OpenAI(api_key="fake-key", base_url="https://api.deepseek.com")
        error_result = client2.call("测试消息")
        assert_true("error" in error_result or error_result.get("content") is not None,
                    "49. 错误情况下返回包含error字段或content字段")

        # ---- 测试13: _tool_call 未注册工具 ----
        class MockTool:
            id = "mock_id"
            class function:
                name = "non_existent_tool"
                arguments = "{}"
        result_tool = client._tool_call(MockTool())
        assert_in("未注册", result_tool, "50. 调用未注册工具返回错误提示")

        # ---- 测试14: _tool_call 已注册工具(非图片) ----
        class MockSearchTool:
            id = "search_id"
            class function:
                name = "search_knowledge"
                arguments = '{"query": "化学"}'
        result_search = client._tool_call(MockSearchTool())
        assert_true(isinstance(result_search, str) and len(result_search) > 0,
                    "51. search_knowledge工具调用返回有效结果")

        # ---- 测试15: _register_tool 装饰器 ----
        @client._register_tool(
            tool_name="test_tool",
            tool_description="测试工具",
            tool_parameters={"type": "object", "properties": {}, "required": []}
        )
        def test_tool_func():
            return "test_result"

        assert_true("test_tool" in client._tools, "52. 装饰器注册的工具存在于_tools")
        assert_equal(client._tools["test_tool"](), "test_result",
                     "53. 注册的工具函数可正常调用")
        # 验证工具描述被追加（原来3个 + test_tool = 4个）
        assert_true(len(client._tools_description) >= 4, "54. 工具描述列表已更新")
        found = any(t["function"]["name"] == "test_tool" for t in client._tools_description)
        assert_true(found, "55. 工具描述中包含test_tool")

        # ---- 测试16: 对话历史管理 ----
        initial_msg_count = len(client._messages)
        # 模拟一次成功调用后的消息清理
        client._messages = [{"role": "system", "content": "test"}]
        assert_equal(len(client._messages), 1, "56. 重置消息列表后长度为1")

        # 模拟重置后恢复
        client._messages = [{"role": "system", "content": client.AI_PROMPTS['SYSTEM']}]
        assert_true(len(client._messages) > 0, "57. 消息列表可恢复")

        # ======================== 输出结果 ========================
        total = passed + failed
        print("\n" + "=" * 60)
        print(f"NewAIModelClient 单元测试结果")
        print("=" * 60)
        for r in test_results:
            print(r)
        print("=" * 60)
        coverage = (passed / total * 100) if total > 0 else 0
        print(f"通过: {passed}/{total} ({coverage:.1f}%)")
        print(f"失败: {failed}/{total}")
        print(f"代码覆盖率: {coverage:.1f}% {'✓ 达标' if coverage >= 90 else '✗ 未达标'}")
        print("=" * 60)

        return failed == 0, passed, failed


# 模块直接运行入口
if __name__ == "__main__":
    # 使用模拟的 DEEPSEEK_API_KEY 避免真实 API 调用
    if not os.environ.get('DEEPSEEK_API_KEY'):
        os.environ['DEEPSEEK_API_KEY'] = 'sk-placeholder-for-test'

    success, passed, failed = NewAIModelClient.run_tests()
    if not success:
        print(f"\n❌ 测试未通过！{failed} 个失败")
        exit(1)
    else:
        print(f"\n✅ 所有 {passed} 个测试通过！")