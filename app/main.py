import argparse
import os
from random import choice
import sys
import json
import subprocess


from openai import OpenAI

API_KEY = os.getenv("OPENROUTER_API_KEY")
BASE_URL = os.getenv("OPENROUTER_BASE_URL", default="https://openrouter.ai/api/v1")

def read_file(file_path: str) -> str:
    with open(file_path, "r") as f:
        return f.read()

def write_file(file_path: str, content: str) -> None:
    with open(file_path, "w") as f:
        f.write(content)
        
def bash(command: str) -> str:
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    return result.stdout + result.stderr


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set")

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    initial_message = [
      { "role": "user", "content": args.p }
    ]
    
    while True:
        chat = client.chat.completions.create(
            model="anthropic/claude-haiku-4.5",
            messages=initial_message,
            tools=[
                {
                  "type": "function",
                  "function": {
                    "name": "Read",
                    "description": "Read and return the contents of a file",
                    "parameters": {
                      "type": "object",
                      "properties": {
                        "file_path": {
                          "type": "string",
                          "description": "The path to the file to read"
                        }
                      },
                      "required": ["file_path"]
                    }
                  }
                },
                {
                  "type": "function",
                  "function": {
                    "name": "Write",
                    "description": "Write content to a file",
                    "parameters": {
                      "type": "object",
                      "required": ["file_path", "content"],
                      "properties": {
                        "file_path": {
                          "type": "string",
                          "description": "The path of the file to write to"
                        },
                        "content": {
                          "type": "string",
                          "description": "The content to write to the file"
                        }
                      }
                    }
                  }
                },
                {
                  "type": "function",
                  "function": {
                    "name": "Bash",
                    "description": "Execute a shell command",
                    "parameters": {
                      "type": "object",
                      "required": ["command"],
                      "properties": {
                        "command": {
                          "type": "string",
                          "description": "The command to execute"
                        }
                      }
                    }
                  }
                }
            ]
        )

        if not chat.choices or len(chat.choices) == 0:
            raise RuntimeError("no choices in response")
        
        choice = chat.choices[0]
        
        initial_message.append(choice.message)
        
        # b. Add each tool call result to your messages array. Every tool result must:
        # Have the role field set to "tool"
        # Reference the corresponding tool_call_id
        # Include the tool call result as its content
        
        if choice.message.tool_calls:
            function_call = choice.message.tool_calls[0]
            function_name = function_call.function.name
            function_args = function_call.function.arguments

            if function_name == "Read":
                file_path = json.loads(function_args)["file_path"]
                with open(file_path, "r") as f:
                    file_contents = f.read()
                
                initial_message.append({
                    "role": "tool",
                    "tool_call_id": function_call.id,
                    "content": file_contents
                })
            elif function_name == "Write":
                file_path = json.loads(function_args)["file_path"]
                content = json.loads(function_args)["content"]
                write_file(file_path, content)
                
                initial_message.append({
                    "role": "tool",
                    "tool_call_id": function_call.id,
                    "content": f"File {file_path} has been written."
                })
            elif function_name == "Bash":
                command = json.loads(function_args)["command"]
                result = bash(command)
                
                initial_message.append({
                    "role": "tool",
                    "tool_call_id": function_call.id,
                    "content": result
                })
            else:
                print(chat.choices[0].message.content, file=sys.stdout)
                break
        else:
            print(chat.choices[0].message.content, file=sys.stdout)
            break


if __name__ == "__main__":
    main()
