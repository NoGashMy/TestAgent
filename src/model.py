"""
AI模型交互模块 - AIModelClient 类封装Qwen-VL-Max API调用与所有AI提示词
"""

import json
import logging
import base64
import requests
from config import config

logger = logging.getLogger('test_agent')


class AIModelClient:
    """AI 模型交互统一封装：提示词管理、消息构建、API 调用"""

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