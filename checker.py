#!/usr/bin/env python3
import json
import time
import sys
import os
from datetime import datetime
from typing import List, Dict, Any
import requests
from rich.console import Console
from rich.table import Table
from rich.live import Live
from rich.panel import Panel
from rich.text import Text


def load_config(config_path: str = "config.json") -> Dict[str, Any]:
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"Error: Config file '{config_path}' not found.")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in config file: {e}")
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


def test_model(base_url: str, api_key: str, model_id: str) -> Dict[str, Any]:
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model_id,
        "messages": [
            {"role": "user", "content": "hi"}
        ]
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
                result["status"] = "success"
                result["message"] = content
            else:
                result["message"] = f"Unexpected response format: {data}"
        else:
            try:
                error_data = response.json()
                result["message"] = f"Error: {error_data}"
            except:
                result["message"] = f"Error: {response.text}"
    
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
    table = Table(title=title, show_header=True, header_style="bold magenta", border_style="bright_blue")
    
    table.add_column("模型", style="cyan", no_wrap=False, width=35)
    table.add_column("状态", justify="center", style="green", width=8)
    table.add_column("时间", justify="right", style="yellow", width=8)
    table.add_column("回应", style="white", no_wrap=False)
    
    for result in results:
        model_id = result.get("model_id", "")
        status = result.get("status", "testing")
        response_time = result.get("response_time", 0)
        message = result.get("message", "")
        
        if status == "success":
            status_icon = "[green]✓ 成功[/green]"
        elif status == "failed":
            status_icon = "[red]✗ 失败[/red]"
        elif status == "testing":
            status_icon = "[yellow]⟳ 测试中[/yellow]"
        else:
            status_icon = "[dim]- 等待[/dim]"
        
        time_str = f"{response_time:.2f}s" if response_time > 0 else "-"
        
        if len(message) > 100:
            message = message[:97] + "..."
        
        if status == "failed":
            message = f"[red]{message}[/red]"
        
        table.add_row(model_id, status_icon, time_str, message)
    
    return table


def main():
    console = Console()
    
    console.print(Panel.fit("🤖 [bold cyan]LLM 模型测试工具[/bold cyan]", border_style="bright_blue"))
    
    config = load_config()
    providers = config.get("providers", [])
    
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
            for i, model_id in enumerate(model_ids):
                result_idx = start_idx + i
                all_results[result_idx]["status"] = "testing"
                live.update(create_table(all_results))
                
                result = test_model(base_url, api_key, model_id)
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
