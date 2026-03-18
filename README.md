# LLM Provider Checker

一个用于测试大模型提供商的命令行检测工具，支持所有使用 OpenAI Compatible 协议的提供商。

## 功能特性

- 🎨 **实时更新TUI界面** - 使用rich库创建美观的实时更新表格
- 🔍 自动获取提供商的所有可用模型
- ✅ 向每个模型发送测试消息并实时显示结果
- ⏱️ 记录响应时间、状态码和返回内容
- 🎯 彩色状态标记（成功/失败/测试中）
- 📊 使用表格格式清晰展示测试结果
- 🔄 支持多个提供商同时测试
- ⚡ **并行测试** - 多模型并发检测，大幅缩短等待时间（可配置并发数）
- 🔁 **自动重试** - 网络异常时自动重试最多3次
- 🤖 自动识别Claude模型并添加max_tokens参数
- 📝 **自动保存测试日志** - 每次测试自动生成时间戳命名的JSON日志文件，包含完整测试结果

## 安装依赖

```bash
pip install -r requirements.txt
```

## 配置

### 首次使用（自动创建配置）

首次运行程序时，如果没有 `config.json` 文件，程序会自动创建一个样例配置文件：

```bash
python checker.py
```

程序会：
1. ✅ 自动创建 `config.json` 样例文件
2. 📝 显示配置步骤指引
3. 🚫 等待你修改配置后再运行

### 手动创建配置

也可以手动复制示例配置文件：
```bash
cp config.example.json config.json
```

### 编辑配置文件

编辑 `config.json` 文件，添加你要测试的提供商信息：

```json
{
  "test_prompt": "你是谁？用中文回答",
  "providers": [
    {
      "name": "OpenAI",
      "base_url": "https://api.openai.com/v1",
      "api_key": "sk-your-api-key-here",
      "active": true
    },
    {
      "name": "Anthropic",
      "base_url": "https://api.anthropic.com/v1",
      "api_key": "sk-ant-your-api-key-here",
      "active": true
    },
    {
      "name": "自定义提供商（已禁用）",
      "base_url": "https://your-provider.com/v1",
      "api_key": "your-api-key-here",
      "active": false
    }
  ]
}
```

**参数说明：**
- `test_prompt`: 发送给每个模型的测试提示词（可选，默认为 `"你是谁？用中文回答"`）
- `name`: 提供商名称（自定义，用于显示）
- `base_url`: API 基础 URL（通常以 /v1 结尾）
- `api_key`: API 密钥
- `active`: 是否启用该提供商（`true` 启用，`false` 跳过，默认为 `true`）

**特殊说明：**
- Claude模型会自动添加 `max_tokens: 1000` 参数
- 支持任何使用OpenAI Compatible协议的提供商
- 将 `active` 设为 `false` 可临时禁用某个提供商而无需删除配置

## 使用方法

运行检测程序：

```bash
python checker.py
```

程序会：
1. 读取配置文件中的提供商信息（跳过 `active: false` 的提供商）
2. 从每个提供商获取可用模型列表
3. 向每个模型发送测试提示词（默认：`"你是谁？用中文回答"`）
4. 并行发起请求（默认最多5个并发），网络异常时自动重试（最多3次）
5. 记录响应时间和结果
6. 以表格形式展示所有测试结果

## 并行测试

程序默认启用并行测试模式，同时对多个模型发起请求，大幅缩短整体测试时间。

相关参数在 `checker.py` 顶部可调整：

```python
PARALLEL_ENABLED = True   # 是否开启并行（True/False）
MAX_PARALLEL = 5          # 最大并行数（并发线程数）
```

## 重试机制

对于网络级别的错误（连接失败、超时等），程序会自动重试最多 **3 次**，每次重试间隔 1 秒。若服务器已返回响应（无论成功或失败），则不会重试。

## 界面特性

程序使用Rich库创建了美观的TUI界面，提供：

- 🎨 **实时更新表格** - 测试过程中表格会实时更新显示进度
- ✓ **状态图标** - 绿色✓表示成功，红色✗表示失败，黄色⟳表示测试中
- 🎨 **彩色输出** - 不同状态使用不同颜色高亮显示
- ⏱️ **响应时间** - 精确到毫秒的响应时间统计
- 📝 **详细信息** - 显示模型的实际回复内容或错误信息（支持中文感知截断）

界面布局：
- 左侧：模型名称（蓝色）
- 中间：状态标记（成功/失败/测试中）
- 右侧：响应时间（黄色）
- 最右：回复内容或错误信息

## 日志文件

每次测试完成后，程序会自动在 `logs/` 目录下创建一个JSON格式的日志文件，文件名格式为 `test_YYYYMMDD_HHMMSS.json`。

日志文件内容包括：
- **test_time**: 测试时间
- **total_models**: 测试的模型总数
- **successful**: 成功的模型数量
- **failed**: 失败的模型数量
- **results**: 每个模型的详细测试结果
  - `provider`: 提供商名称
  - `model_id`: 模型ID
  - `status`: 测试状态（success/failed）
  - `status_code`: HTTP状态码
  - `response_time`: 响应时间（秒）
  - `message`: 完整的返回内容或错误信息（不截断）

示例日志文件 `logs/test_20241004_223000.json`:
```json
{
  "test_time": "2024-10-04 22:30:00",
  "total_models": 3,
  "successful": 2,
  "failed": 1,
  "results": [
    {
      "provider": "OpenAI",
      "model_id": "gpt-3.5-turbo",
      "status": "success",
      "status_code": 200,
      "response_time": 1.23,
      "message": "Hello! How can I assist you today?"
    }
  ]
}
```

## 注意事项

- 确保提供的 API 密钥有效且有足够的配额
- 测试过程中会产生少量 API 调用费用
- 并行模式下测试速度显著提升，但并发数过高可能受到API限速
- 默认超时时间为 60 秒，网络异常最多重试 3 次
