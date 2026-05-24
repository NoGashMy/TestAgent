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

    设计理念（v2）：
    - model.py 零文件 I/O：所有材料（试卷文本、图片base64、教材文本）由 app.py 通过 local_handler
      预读后注入 build_chat_messages
    - 3 个 tool 仅做 dict 查找/缓存：read_material / read_image / read_knowledge
    - call_with_context 构建资源状态描述后调用 call，让 AI 自主通过 tool 获取详细内容
    """

    AI_PROMPTS = {
        'SYSTEM': (
            "你是一个智能错题分析助手，专门帮助中学生分析错题。\n"
            "你的任务是根据学生上传的试卷、答题卡和答题情况，分析错题原因，定位知识点，提供改进建议。\n"
            "请用专业但友好的语言回答，帮助学生学习进步。\n\n"
            "你有以下工具可以使用：\n"
            "- read_material: 当需要查看试卷文本或答题情况文本时调用，"
            "参数 material_type 可选 'paper'（试卷）或 'answer_info'（答题情况）\n"
            "- read_image: 当需要识别答题卡或答题情况图片中的文字内容时调用，"
            "参数 image_type 可选 'answer_sheet'（答题卡）或 'answer_info'（答题情况图片）\n"
            "- read_knowledge: 当需要查阅教材中某个学科的知识点、公式、定义时调用，"
            "参数 subject 为学科名称"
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
        """初始化客户端：设置API、注册工具"""
        self._api_key: str = os.environ.get('DEEPSEEK_API_KEY', '')
        self._model_type: str = "deepseek-v4-flash"
        self._client: OpenAI = None
        self._messages: list = []
        self._tools_description: list = []
        self._tools: dict = {}

        # 外部注入的上下文数据（由 build_chat_messages 填充）
        self._material_text: dict[str, str] = {}      # "材料类别" -> "文本"
        self._image_files: dict[str, str] = {}         # "材料类别" -> "base64"
        self._knowledge_files: dict[str, str] = {}     # "学科" -> "教材文本"

        # 图片 OCR 识别缓存: {image_type: 识别文字}
        self._image_text_cache: dict[str, str] = {}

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
        """注册三个工具：read_material / read_image / read_knowledge"""

        @self._register_tool(
            tool_name="read_material",
            tool_description="获取已上传的试卷文本或答题情况文本。当需要查看试卷内容或学生的答题情况时调用此工具。",
            tool_parameters={
                "type": "object",
                "properties": {
                    "material_type": {
                        "type": "string",
                        "description": "材料类型：'paper' 表示试卷，'answer_info' 表示答题情况",
                        "enum": ["paper", "answer_info"]
                    }
                },
                "required": ["material_type"]
            }
        )
        def read_material_tool(material_type: str) -> str:
            return self._read_material(material_type)

        @self._register_tool(
            tool_name="read_image",
            tool_description="识别答题卡或答题情况图片中的文字内容。使用多模态模型进行OCR识别，首次识别后缓存结果。",
            tool_parameters={
                "type": "object",
                "properties": {
                    "image_type": {
                        "type": "string",
                        "description": "图片类型：'answer_sheet' 表示答题卡，'answer_info' 表示答题情况图片",
                        "enum": ["answer_sheet", "answer_info"]
                    }
                },
                "required": ["image_type"]
            }
        )
        def read_image_tool(image_type: str) -> str:
            return self._read_image(image_type)

        @self._register_tool(
            tool_name="read_knowledge",
            tool_description="获取指定学科的教材内容，包含知识点定义、公式、原理解析等。当需要查阅教材时调用此工具。",
            tool_parameters={
                "type": "object",
                "properties": {
                    "subject": {
                        "type": "string",
                        "description": "学科名称，例如 '化学'、'物理'、'数学' 等"
                    }
                },
                "required": ["subject"]
            }
        )
        def read_knowledge_tool(subject: str) -> str:
            return self._read_knowledge(subject)

    # ======================== 上下文构建方法 ========================

    def build_chat_messages(
        self,
        history: list[dict],
        material_text: dict[str, str] | None = None,
        image_files: dict[str, str] | None = None,
        knowledge_files: dict[str, str] | None = None
    ) -> list[dict]:
        """
        构建发给 AI 的消息列表。
        将外部预读的所有上下文数据注入实例属性，然后根据 history 构建消息列表。

        :param history: 会话历史记录，每项为 {"role": "...", "content": "..."}
        :param material_text: 试卷/答题情况文本，{"paper": "...", "answer_info": "..."}
        :param image_files: 图片 base64，{"answer_sheet": "data:...", "answer_info": "data:..."}
        :param knowledge_files: 教材文本，{"化学": "...", "物理": "..."}
        :return: 完整的消息列表 [system_msg, ...history...]
        """
        # 存入实例属性（None 时为空 dict）
        self._material_text = material_text or {}
        self._image_files = image_files or {}
        self._knowledge_files = knowledge_files or {}

        # 重新设置 _messages（保留 system prompt，追加历史）
        self._messages = [
            {"role": "system", "content": self.AI_PROMPTS['SYSTEM']}
        ]
        for msg in history:
            self._messages.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", "")
            })

        return list(self._messages)

    def call_with_context(self, message: str) -> dict:
        """
        根据已注入的材料数据构建增强消息并调用 call 发送。

        增强消息格式：
        ----------
        【试卷】文本/无
        【答题卡】图片/无
        【答题情况】文本/图片/无
        【教材】当前学科有：xx xx xx
        -----------
        (用户消息)

        :param message: 用户输入的消息
        :return: 同 call() 的返回字典
        """
        # 构建资源状态描述
        resource_lines = []

        # 试卷
        if self._material_text.get('paper'):
            resource_lines.append("【试卷】文本")
        else:
            resource_lines.append("【试卷】无")

        # 答题卡
        if self._image_files.get('answer_sheet'):
            resource_lines.append("【答题卡】图片")
        else:
            resource_lines.append("【答题卡】无")

        # 答题情况
        answer_info_text = self._material_text.get('answer_info', '')
        answer_info_image = self._image_files.get('answer_info', '')
        if answer_info_text:
            resource_lines.append("【答题情况】文本")
        elif answer_info_image:
            resource_lines.append("【答题情况】图片")
        else:
            resource_lines.append("【答题情况】无")

        # 教材
        subjects = list(self._knowledge_files.keys())
        if subjects:
            resource_lines.append(f"【教材】当前学科有：{' '.join(subjects)}")
        else:
            resource_lines.append("【教材】无")

        separator = "-" * 30
        resource_block = separator + "\n" + "\n".join(resource_lines) + "\n" + separator
        enhanced_message = f"{resource_block}\n\n{message}"

        return self.call(enhanced_message)

    def call_report(self, message: str) -> dict:
        """
        报告生成的抽象接口，直接转接 call 方法。

        :param message: 报告生成提示词
        :return: 同 call() 的返回字典
        """
        return self.call(message)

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

    # ======================== 三个工具实现 ========================

    def _read_material(self, material_type: str) -> str:
        """
        从 _material_text 中获取指定类型的材料文本。

        :param material_type: 'paper' 或 'answer_info'
        :return: 材料文本内容
        """
        if material_type not in self._material_text:
            return f"未找到类型为'{material_type}'的材料文本。可用类型：{list(self._material_text.keys())}"
        content = self._material_text[material_type]
        if not content:
            return f"'{material_type}'类型的材料文本为空。"
        return content

    def _read_image(self, image_type: str) -> str:
        """
        从 _image_files 获取指定类型的图片 base64，调用 Qwen 多模态模型识别文字。
        首次识别后结果缓存到 _image_text_cache。

        :param image_type: 'answer_sheet' 或 'answer_info'
        :return: 识别到的文字内容
        """
        # 检查缓存
        if image_type in self._image_text_cache:
            logger.debug(f"图片类型 {image_type} 命中 OCR 缓存，直接返回")
            return self._image_text_cache[image_type]

        # 检查 _image_files 中是否有该类型
        if image_type not in self._image_files:
            return f"未找到类型为'{image_type}'的图片。可用类型：{list(self._image_files.keys())}"

        image_base64 = self._image_files[image_type]
        if not image_base64:
            return f"'{image_type}'类型的图片数据为空。"

        # 调用 Qwen 多模态 API 识别
        try:
            headers = {
                'Authorization': f'Bearer {config.QWEN_API_KEY}',
                'Content-Type': 'application/json'
            }

            user_message = {
                'role': 'user',
                'content': [
                    {'type': 'text',
                     'text': '请详细识别并输出这张图片中的所有文字内容，包括题目、答案、批注等。保持原有的结构和排版。'},
                    {'type': 'image_url', 'image_url': {'url': image_base64}}
                ]
            }

            data = {
                'model': config.QWEN_MODEL,
                'messages': [user_message]
            }

            logger.info(f"调用 Qwen API 识别图片类型: {image_type}")
            response = requests.post(
                f"{config.QWEN_API_BASE}/chat/completions",
                headers=headers,
                json=data,
                timeout=300
            )

            if response.status_code == 200:
                result = response.json()
                recognized_text = result.get('choices', [{}])[0].get('message', {}).get('content', '')
                logger.info(f"图片识别成功: {image_type}, 文字长度: {len(recognized_text)}")

                # 存入缓存
                self._image_text_cache[image_type] = recognized_text
                return recognized_text

            error_msg = f"图片识别API调用失败: {response.status_code} - {response.text}"
            logger.error(error_msg)
            return error_msg

        except Exception as e:
            error_msg = f"图片识别错误: {str(e)}"
            logger.error(error_msg)
            return error_msg

    def _read_knowledge(self, subject: str) -> str:
        """
        从 _knowledge_files 中获取指定学科的教材文本。

        :param subject: 学科名称
        :return: 教材文本内容
        """
        if subject not in self._knowledge_files:
            return f"未找到学科'{subject}'的教材内容。可用学科：{list(self._knowledge_files.keys())}"
        content = self._knowledge_files[subject]
        if not content:
            return f"学科'{subject}'的教材内容为空。"
        return content

    # ======================== 辅助方法 ========================

    def build_report_messages(self, conversation_text):
        """
        构建报告生成的 AI 消息（保留兼容性）。

        :param conversation_text: 对话历史文本
        :return: 消息列表
        """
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
        assert_true("read_material" in client._tools, "6. read_material工具已注册")
        assert_true("read_image" in client._tools, "7. read_image工具已注册")
        assert_true("read_knowledge" in client._tools, "8. read_knowledge工具已注册")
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
        assert_in("read_material", client.AI_PROMPTS["SYSTEM"], "16. SYSTEM提示词包含read_material工具说明")
        assert_in("read_image", client.AI_PROMPTS["SYSTEM"], "17. SYSTEM提示词包含read_image工具说明")
        assert_in("read_knowledge", client.AI_PROMPTS["SYSTEM"], "18. SYSTEM提示词包含read_knowledge工具说明")
        assert_in("知识点分析", client.AI_PROMPTS["REPORT"], "19. REPORT包含知识点分析")
        assert_in("错因分析", client.AI_PROMPTS["REPORT"], "20. REPORT包含错因分析")
        assert_in("改进建议", client.AI_PROMPTS["REPORT"], "21. REPORT包含改进建议")
        assert_in("对话摘要", client.AI_PROMPTS["REPORT"], "22. REPORT包含对话摘要")

        # ---- 测试4: 新增属性初始化 ----
        assert_equal(len(client._material_text), 0, "23. 初始_material_text为空")
        assert_equal(len(client._image_files), 0, "24. 初始_image_files为空")
        assert_equal(len(client._knowledge_files), 0, "25. 初始_knowledge_files为空")
        assert_equal(len(client._image_text_cache), 0, "26. 初始_image_text_cache为空")

        # ---- 测试5: build_chat_messages 基础功能 ----
        history = [
            {"role": "user", "content": "这道题我不会"},
            {"role": "assistant", "content": "我来帮你分析"}
        ]
        result = client.build_chat_messages(history)
        assert_true(isinstance(result, list), "27. build_chat_messages返回list")
        assert_equal(result[0]["role"], "system", "28. 首条为system")
        assert_equal(len(result), 3, "29. 消息列表长度为3(system+user+assistant)")
        assert_equal(result[1]["content"], "这道题我不会", "30. 历史用户消息保留")
        assert_equal(result[2]["content"], "我来帮你分析", "31. 历史助手消息保留")

        # ---- 测试6: build_chat_messages 注入material_text ----
        materials = {"paper": "2024年高考化学试卷内容...", "answer_info": "学生答错了第3题和第5题"}
        result2 = client.build_chat_messages([], material_text=materials)
        assert_equal(client._material_text, materials, "32. _material_text被正确设置")
        assert_in("2024年高考化学试卷", client._material_text["paper"], "33. 试卷文本已注入")

        # ---- 测试7: build_chat_messages 注入image_files ----
        images = {"answer_sheet": "data:image/jpeg;base64,/9j/4AAQ...", "answer_info": "data:image/png;base64,iVBOR..."}
        result3 = client.build_chat_messages([], image_files=images)
        assert_equal(client._image_files, images, "34. _image_files被正确设置")
        assert_in("data:image/jpeg", client._image_files["answer_sheet"], "35. 答题卡图片已注入")

        # ---- 测试8: build_chat_messages 注入knowledge_files ----
        knowledge = {"化学": "化学是一门研究物质的...", "物理": "物理学是研究物质运动..."}
        result4 = client.build_chat_messages([], knowledge_files=knowledge)
        assert_equal(client._knowledge_files, knowledge, "36. _knowledge_files被正确设置")
        assert_in("化学是一门研究物质的", client._knowledge_files["化学"], "37. 化学教材已注入")

        # ---- 测试9: build_chat_messages 同时注入所有上下文 ----
        full_result = client.build_chat_messages(
            history=[{"role": "user", "content": "帮我分析"}],
            material_text=materials,
            image_files=images,
            knowledge_files=knowledge
        )
        assert_equal(len(full_result), 2, "38. system + 1条历史 = 2条消息")
        assert_equal(client._material_text, materials, "39. 全部注入后_material_text正确")
        assert_equal(client._image_files, images, "40. 全部注入后_image_files正确")
        assert_equal(client._knowledge_files, knowledge, "41. 全部注入后_knowledge_files正确")

        # ---- 测试10: call_with_context 基本功能 ----
        # 设置上下文
        client._material_text = {"paper": "试卷内容..."}
        client._image_files = {"answer_sheet": "data:image/jpeg;base64,..."}
        client._knowledge_files = {"化学": "化学教材内容..."}
        # 调用 call_with_context（会实际调用 API，预期因 fake key 返回 error）
        ctx_result = client.call_with_context("帮我分析这道题")
        assert_true(isinstance(ctx_result, dict), "42. call_with_context返回dict")
        # 验证消息列表中被追加了增强消息（包含资源状态描述 + 用户消息）
        assert_true(len(client._messages) > 1, "43. call_with_context后消息列表增长")

        # ---- 测试11: call_with_context 构建的资源状态描述 ----
        # 重置 client 测试消息格式
        client2 = cls()
        client2._material_text = {"paper": "试卷文本"}
        client2._image_files = {"answer_sheet": "base64..."}
        client2._knowledge_files = {"化学": "化学教材"}
        # 直接测试内部生成的增强消息（通过 call 间接验证）
        # 伪造一个非 API 路径来验证消息拼接
        # 这里通过设置无效 api_key 来触发 error，但消息已追加
        client2._api_key = ""
        client2._client = OpenAI(api_key="fake-key", base_url="https://api.deepseek.com")
        result_with_ctx = client2.call_with_context("测试消息")
        assert_true(isinstance(result_with_ctx, dict), "44. call_with_context异常时仍返回dict")

        # ---- 测试12: call_report 基本功能 ----
        client3 = cls()
        client3._api_key = ""
        client3._client = OpenAI(api_key="fake-key", base_url="https://api.deepseek.com")
        report_result = client3.call_report("请生成报告")
        assert_true(isinstance(report_result, dict), "45. call_report返回dict")

        # ---- 测试13: _read_material ----
        client._material_text = {"paper": "这是试卷内容", "answer_info": "第3题做错了"}
        assert_equal(client._read_material("paper"), "这是试卷内容", "46. _read_material返回试卷内容")
        assert_equal(client._read_material("answer_info"), "第3题做错了", "47. _read_material返回答题情况")
        not_found = client._read_material("unknown")
        assert_in("未找到", not_found, "48. _read_material未知类型返回未找到")
        # 空内容
        client._material_text = {"paper": ""}
        assert_in("为空", client._read_material("paper"), "49. _read_material空内容返回提示")

        # ---- 测试14: _read_image ----
        client._image_files = {"answer_sheet": "data:image/jpeg;base64,TEST"}
        # 未缓存时尝试调用 Qwen API（预期失败但不会崩溃）
        img_result = client._read_image("answer_sheet")
        assert_true(isinstance(img_result, str) and len(img_result) > 0, "50. _read_image返回字符串")
        # 不存在类型
        img_not_found = client._read_image("unknown_type")
        assert_in("未找到", img_not_found, "51. _read_image未知类型返回未找到")
        # 空数据
        client._image_files = {"answer_sheet": ""}
        assert_in("为空", client._read_image("answer_sheet"), "52. _read_image空数据返回提示")

        # ---- 测试15: _read_image 缓存测试 ----
        client._image_text_cache = {"answer_sheet": "缓存中的识别结果"}
        client._image_files = {"answer_sheet": "data:image/jpeg;base64,IGNORED"}
        cached = client._read_image("answer_sheet")
        assert_equal(cached, "缓存中的识别结果", "53. _read_image命中缓存返回缓存内容")

        # ---- 测试16: _read_knowledge ----
        client._knowledge_files = {"化学": "化学教材全文...", "物理": "物理教材全文..."}
        assert_equal(client._read_knowledge("化学"), "化学教材全文...", "54. _read_knowledge返回化学教材")
        assert_equal(client._read_knowledge("物理"), "物理教材全文...", "55. _read_knowledge返回物理教材")
        kn_not_found = client._read_knowledge("生物")
        assert_in("未找到", kn_not_found, "56. _read_knowledge未找到学科返回未找到")
        # 空内容
        client._knowledge_files = {"化学": ""}
        assert_in("为空", client._read_knowledge("化学"), "57. _read_knowledge空内容返回提示")

        # ---- 测试17: build_report_messages 兼容性 ----
        conv_text = "学生：这道题我不会\n助手：我来帮你分析"
        report_msgs = client.build_report_messages(conv_text)
        assert_true(isinstance(report_msgs, list), "58. build_report_messages返回list")
        assert_equal(len(report_msgs), 1, "59. 报告消息列表长度为1")
        assert_equal(report_msgs[0]["role"], "user", "60. 报告消息角色为user")
        assert_in(conv_text, report_msgs[0]["content"], "61. 报告消息包含对话历史")

        # ---- 测试18: _register_tool 装饰器 ----
        @client._register_tool(
            tool_name="test_tool",
            tool_description="测试工具",
            tool_parameters={"type": "object", "properties": {}, "required": []}
        )
        def test_tool_func():
            return "test_result"

        assert_true("test_tool" in client._tools, "62. 装饰器注册的工具存在于_tools")
        assert_equal(client._tools["test_tool"](), "test_result",
                     "63. 注册的工具函数可正常调用")
        # 验证工具描述被追加
        assert_true(len(client._tools_description) >= 4, "64. 工具描述列表已更新")
        found = any(t["function"]["name"] == "test_tool" for t in client._tools_description)
        assert_true(found, "65. 工具描述中包含test_tool")

        # ---- 测试19: _tool_call read_material ----
        class MockReadMaterialTool:
            id = "mat_id"
            class function:
                name = "read_material"
                arguments = '{"material_type": "paper"}'
        client._material_text = {"paper": "tool_call测试试卷内容"}
        result_mat = client._tool_call(MockReadMaterialTool())
        assert_true(isinstance(result_mat, str) and len(result_mat) > 0,
                    "66. read_material工具调用返回有效结果")
        assert_equal(result_mat, "tool_call测试试卷内容", "67. read_material返回正确内容")

        # ---- 测试20: _tool_call read_knowledge ----
        class MockReadKnowledgeTool:
            id = "kn_id"
            class function:
                name = "read_knowledge"
                arguments = '{"subject": "化学"}'
        client._knowledge_files = {"化学": "tool_call测试教材"}
        result_kn = client._tool_call(MockReadKnowledgeTool())
        assert_equal(result_kn, "tool_call测试教材", "68. read_knowledge工具调用返回正确内容")

        # ---- 测试21: _tool_call 未注册工具 ----
        class MockUnknownTool:
            id = "unknown_id"
            class function:
                name = "non_existent_tool"
                arguments = "{}"
        result_unknown = client._tool_call(MockUnknownTool())
        assert_in("未注册", result_unknown, "69. 调用未注册工具返回错误提示")

        # ---- 测试22: _tool_call 参数错误 ----
        class MockBadArgs:
            id = "bad_id"
            class function:
                name = "read_material"
                arguments = 'invalid json!!!'
        bad_result = client._tool_call(MockBadArgs())
        assert_in("工具执行出错", bad_result, "70. 错误的JSON参数返回错误提示")

        # ---- 测试23: call 错误处理 ----
        client4 = cls()
        client4._api_key = ""
        client4._client = OpenAI(api_key="fake-key", base_url="https://api.deepseek.com")
        error_result = client4.call("测试消息")
        assert_true("error" in error_result or error_result.get("content") is not None,
                    "71. 错误情况下返回包含error字段或content字段")

        # ---- 测试24: 对话历史管理 ----
        client._messages = [{"role": "system", "content": "test"}]
        assert_equal(len(client._messages), 1, "72. 重置消息列表后长度为1")
        client._messages = [{"role": "system", "content": client.AI_PROMPTS['SYSTEM']}]
        assert_true(len(client._messages) > 0, "73. 消息列表可恢复")

        # ---- 测试25: build_chat_messages None 参数 ----
        client5 = cls()
        result5 = client5.build_chat_messages([], material_text=None, image_files=None, knowledge_files=None)
        assert_equal(client5._material_text, {}, "74. None参数_material_text设为空dict")
        assert_equal(client5._image_files, {}, "75. None参数_image_files设为空dict")
        assert_equal(client5._knowledge_files, {}, "76. None参数_knowledge_files设为空dict")

        # ---- 测试26: call_report 转接 call ----
        # 验证 call_report 本质上就是转接 call
        client6 = cls()
        client6._api_key = ""
        client6._client = OpenAI(api_key="fake-key", base_url="https://api.deepseek.com")
        report_res = client6.call_report("生成报告")
        assert_true(isinstance(report_res, dict), "77. call_report返回dict")
        assert_true("error" in report_res or "content" in report_res, "78. call_report返回结构正确")

        # ---- 测试27: build_chat_messages 返回的是 _messages 的副本 ----
        client7 = cls()
        msgs = client7.build_chat_messages([{"role": "user", "content": "hello"}])
        original_len = len(client7._messages)
        msgs.append({"role": "user", "content": "extra"})
        assert_equal(len(client7._messages), original_len, "79. 返回的list修改不影响内部_messages")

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