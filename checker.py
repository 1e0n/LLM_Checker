#!/usr/bin/env python3
import json
import time
import sys
import os
from datetime import datetime
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from rich.console import Console
from rich.table import Table
from rich import box
from rich.live import Live
from rich.panel import Panel
from rich.text import Text

# 并行检查开关与并行度
PARALLEL_ENABLED = True
MAX_PARALLEL = 5

# 保底测试提示词（配置文件中可覆盖）
DEFAULT_TEST_PROMPT = "你是谁？用中文回答"


def create_sample_config(config_path: str = "config.json") -> None:
    sample_config = {
        "test_prompt": "你是谁？用中文回答",
        "providers": [
            {
                "name": "Provider1",
                "base_url": "https://api.example.com/v1",
                "api_key": "请在此处填入您的API密钥"
            },
            {
                "name": "Provider2",
                "base_url": "https://api.another-example.com/v1",
                "api_key": "请在此处填入您的API密钥"
            }
        ]
    }
    
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(sample_config, f, ensure_ascii=False, indent=2)


def load_config(config_path: str = "config.json") -> Dict[str, Any]:
    if not os.path.exists(config_path):
        console = Console()
        console.print(f"\n[yellow]⚠️  未找到配置文件 '{config_path}'[/yellow]")
        console.print(f"[green]✓ 已自动创建样例配置文件: {config_path}[/green]\n")
        
        create_sample_config(config_path)
        
        console.print("[bold cyan]请按以下步骤操作：[/bold cyan]")
        console.print("1. 打开 config.json 文件")
        console.print("2. 修改 'name' 为提供商名称（可自定义）")
        console.print("3. 修改 'base_url' 为实际的API端点URL")
        console.print("4. 修改 'api_key' 为您的真实API密钥")
        console.print("5. 可以添加更多提供商配置")
        console.print("\n[dim]配置完成后，请重新运行程序[/dim]\n")
        sys.exit(0)
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        active_providers = []
        for provider in config.get("providers", []):
            if provider.get("active", True) is False:
                continue
            
            api_key = provider.get("api_key", "")
            if "请在此处填入" in api_key or "example" in api_key.lower():
                console = Console()
                console.print(f"\n[red]❌ 错误: 检测到未配置的API密钥[/red]")
                console.print(f"[yellow]提供商 '{provider.get('name', 'Unknown')}' 的API密钥未正确配置[/yellow]")
                console.print("\n[cyan]请打开 config.json 文件并填入真实的API密钥[/cyan]\n")
                sys.exit(1)
            
            active_providers.append(provider)
        
        config["providers"] = active_providers
        return config
    except json.JSONDecodeError as e:
        console = Console()
        console.print(f"\n[red]错误: 配置文件JSON格式错误: {e}[/red]\n")
        sys.exit(1)


def get_models(base_url: str, api_key: str) -> tuple[List[str], str]:
    url = f"{base_url.rstrip('/')}/models"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        if "data" in data:
            model_ids = [model["id"] for model in data["data"]]
            return model_ids, "success"
        else:
            return [], f"Unexpected response format: {data}"
    except requests.exceptions.RequestException as e:
        return [], f"Error fetching models: {str(e)}"
    except Exception as e:
        return [], f"Unexpected error: {str(e)}"


def test_model(base_url: str, api_key: str, model_id: str, test_prompt: str = "") -> Dict[str, Any]:
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model_id,
        "messages": [
            {"role": "user", "content": test_prompt or DEFAULT_TEST_PROMPT}
        ],
        "stream": False
    }

    if "claude" in model_id.lower():
        payload["max_tokens"] = 1000

    result = {
        "model_id": model_id,
        "status": "failed",
        "status_code": None,
        "response_time": 0,
        "message": ""
    }

    max_retries = 3

    for attempt in range(max_retries):
        start_time = time.time()

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=60)
            response_time = time.time() - start_time
            result["response_time"] = round(response_time, 2)
            result["status_code"] = response.status_code

            if response.status_code == 200:
                data = response.json()
                if "choices" in data and len(data["choices"]) > 0:
                    content = data["choices"][0]["message"]["content"]
                    content = " ".join(content.splitlines())
                    result["status"] = "success"
                    result["message"] = content
                else:
                    result["message"] = f"Unexpected response format: {data}"
            else:
                try:
                    error_data = response.json()
                    result["message"] = f"Error: {error_data}"
                except (ValueError, requests.exceptions.JSONDecodeError):
                    result["message"] = f"Error: {response.text}"

            # 已收到服务器响应，不再重试
            break

        except requests.exceptions.ConnectionError as e:
            response_time = time.time() - start_time
            result["response_time"] = round(response_time, 2)
            result["message"] = f"Connection error: {str(e)}"
        except requests.exceptions.Timeout:
            response_time = time.time() - start_time
            result["response_time"] = round(response_time, 2)
            result["message"] = "Request timeout (60s)"
        except requests.exceptions.RequestException as e:
            response_time = time.time() - start_time
            result["response_time"] = round(response_time, 2)
            result["message"] = f"Request error: {str(e)}"
        except Exception as e:
            response_time = time.time() - start_time
            result["response_time"] = round(response_time, 2)
            result["message"] = f"Unexpected error: {str(e)}"
            # 非网络异常，不重试
            break

        # 网络异常且还有重试次数
        if attempt < max_retries - 1:
            time.sleep(1)

    return result


def save_log(results: List[Dict[str, Any]], log_dir: str = "logs") -> str:
    os.makedirs(log_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = os.path.join(log_dir, f"test_{timestamp}.json")
    
    log_data = {
        "test_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_models": len(results),
        "successful": sum(1 for r in results if r["status"] == "success"),
        "failed": sum(1 for r in results if r["status"] == "failed"),
        "results": results
    }
    
    with open(log_file, 'w', encoding='utf-8') as f:
        json.dump(log_data, f, ensure_ascii=False, indent=2)
    
    return log_file


def create_table(results: List[Dict[str, Any]], title: str = "LLM 模型测试状态") -> Table:
    table = Table(
        title=title,
        show_header=True,
        header_style="bold magenta",
        border_style="bright_blue",
        show_lines=True,
        box=box.HEAVY_EDGE,
    )
    
    table.add_column("模型", style="cyan", no_wrap=False, width=35)
    table.add_column("状态", justify="center", style="green", width=6)
    table.add_column("时间", justify="right", style="yellow", width=7)
    table.add_column("回应", style="white", no_wrap=False, width=60)
    
    for result in results:
        model_id = result.get("model_id", "")
        status = result.get("status", "testing")
        response_time = result.get("response_time", 0)
        message = result.get("message", "")
        
        if status == "success":
            status_icon = "[green]✓成功[/green]"
        elif status == "failed":
            status_icon = "[red]✗失败[/red]"
        elif status == "testing":
            status_icon = "[yellow]⟳测试[/yellow]"
        else:
            status_icon = "[dim]-等待[/dim]"
        
        time_str = f"{response_time:.2f}s" if response_time > 0 else "-"
        
        message = " ".join(message.splitlines())
        # 按显示宽度截断（中文字符占2格）
        display_width = 0
        truncated = []
        for ch in message:
            w = 2 if '\u4e00' <= ch <= '\u9fff' or '\u3000' <= ch <= '\u303f' or '\uff00' <= ch <= '\uffef' else 1
            if display_width + w > 57:
                truncated.append("...")
                break
            truncated.append(ch)
            display_width += w
        message = "".join(truncated)

        if status == "failed":
            message = f"[red]{message}[/red]"
        
        table.add_row(model_id, status_icon, time_str, message)
    
    return table


def main():
    console = Console()
    
    console.print(Panel.fit("🤖 [bold cyan]LLM 模型测试工具[/bold cyan]", border_style="bright_blue"))
    
    config = load_config()
    providers = config.get("providers", [])
    test_prompt = config.get("test_prompt", "")
    
    if not providers:
        console.print("[red]Error: No providers found in config.json[/red]")
        sys.exit(1)
    
    all_results = []
    
    for provider in providers:
        provider_name = provider.get("name", "Unknown")
        base_url = provider.get("base_url", "")
        api_key = provider.get("api_key", "")
        
        console.print(f"\n[bold]正在测试提供商:[/bold] [cyan]{provider_name}[/cyan]")
        console.print(f"[dim]Base URL: {base_url}[/dim]")
        
        if not base_url or not api_key:
            console.print(f"[yellow]  跳过: 缺少 base_url 或 api_key[/yellow]")
            continue
        
        with console.status("[bold yellow]正在获取可用模型列表...[/bold yellow]"):
            model_ids, fetch_status = get_models(base_url, api_key)
        
        if not model_ids:
            console.print(f"[red]  获取模型失败: {fetch_status}[/red]")
            continue
        
        console.print(f"[green]  找到 {len(model_ids)} 个模型[/green]")
        
        for model_id in model_ids:
            all_results.append({
                "provider": provider_name,
                "model_id": model_id,
                "status": "pending",
                "status_code": None,
                "response_time": 0,
                "message": ""
            })
        
        start_idx = len(all_results) - len(model_ids)
        
        with Live(create_table(all_results), refresh_per_second=4, console=console) as live:
            if PARALLEL_ENABLED:
                max_workers = max(1, int(MAX_PARALLEL))
                with ThreadPoolExecutor(max_workers=max_workers) as executor:
                    future_to_index = {}
                    for i, model_id in enumerate(model_ids):
                        result_idx = start_idx + i
                        all_results[result_idx]["status"] = "testing"
                        live.update(create_table(all_results))
                        future = executor.submit(test_model, base_url, api_key, model_id, test_prompt)
                        future_to_index[future] = result_idx

                    for future in as_completed(future_to_index):
                        result_idx = future_to_index[future]
                        try:
                            result = future.result()
                        except Exception as e:
                            result = {
                                "model_id": all_results[result_idx]["model_id"],
                                "status": "failed",
                                "status_code": None,
                                "response_time": 0,
                                "message": f"Unexpected error: {str(e)}"
                            }
                        result["provider"] = provider_name
                        all_results[result_idx] = result
                        live.update(create_table(all_results))
            else:
                for i, model_id in enumerate(model_ids):
                    result_idx = start_idx + i
                    all_results[result_idx]["status"] = "testing"
                    live.update(create_table(all_results))
                    
                    result = test_model(base_url, api_key, model_id, test_prompt)
                    result["provider"] = provider_name
                    all_results[result_idx] = result
                    
                    live.update(create_table(all_results))
    
    console.print("\n")
    final_table = create_table(all_results, title="📊 最终测试结果")
    console.print(final_table)
    
    success_count = sum(1 for r in all_results if r["status"] == "success")
    failed_count = sum(1 for r in all_results if r["status"] == "failed")
    total_count = len(all_results)
    
    console.print(f"\n[bold]测试完成:[/bold] 总计 {total_count} 个模型, "
                  f"[green]{success_count} 成功[/green], "
                  f"[red]{failed_count} 失败[/red]")
    
    log_file = save_log(all_results)
    console.print(f"\n[dim]测试结果已保存到: {log_file}[/dim]")


if __name__ == "__main__":
    main()
