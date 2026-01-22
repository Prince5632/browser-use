# pyright: reportMissingImports=false
import asyncio
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dotenv import load_dotenv

load_dotenv()

# Third-party imports
import gradio as gr  # type: ignore
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

# Local module imports
from browser_use import Agent, ChatBrowserUse, ChatGoogle, ChatOpenAI
from browser_use.llm import ChatOpenRouter


# Provider configurations with their models
PROVIDERS = {
	'Browser Use (Recommended)': {
		'class': 'ChatBrowserUse',
		'models': ['default'],
		'env_key': 'BROWSER_USE_API_KEY',
		'description': 'Optimized for browser automation - 3-5x faster with SOTA accuracy',
	},
	'OpenRouter': {
		'class': 'ChatOpenRouter',
		'models': [
			'anthropic/claude-sonnet-4',
			'anthropic/claude-3.5-sonnet',
			'openai/gpt-4o',
			'openai/gpt-4o-mini',
			'google/gemini-2.0-flash-exp:free',
			'google/gemini-pro-1.5',
			'deepseek/deepseek-chat',
			'meta-llama/llama-3.1-70b-instruct',
			'mistralai/mistral-large',
		],
		'env_key': 'OPENROUTER_API_KEY',
		'description': 'Access multiple models via OpenRouter API',
	},
	'Google Gemini': {
		'class': 'ChatGoogle',
		'models': [
			'gemini-2.5-flash',
			'gemini-2.5-pro',
			'gemini-2.0-flash',
			'gemini-1.5-flash',
			'gemini-1.5-pro',
		],
		'env_key': 'GOOGLE_API_KEY',
		'description': 'Google Gemini models via Google AI SDK',
	},
	'OpenAI': {
		'class': 'ChatOpenAI',
		'models': [
			'gpt-4o',
			'gpt-4o-mini',
			'gpt-4-turbo',
			'gpt-4',
			'gpt-3.5-turbo',
		],
		'env_key': 'OPENAI_API_KEY',
		'description': 'OpenAI models directly',
	},
}


def get_llm(provider: str, model: str, api_key: str | None = None):
	"""Create LLM instance based on provider and model selection."""
	config = PROVIDERS[provider]
	
	# Use provided API key or fall back to environment variable
	key = api_key.strip() if api_key and api_key.strip() else os.getenv(config['env_key'])
	
	if provider == 'Browser Use (Recommended)':
		return ChatBrowserUse()
	elif provider == 'OpenRouter':
		if not key:
			raise ValueError(f"API key required. Set {config['env_key']} in .env or provide it in the UI")
		return ChatOpenAI(
			model=model,
			base_url='https://openrouter.ai/api/v1',
			api_key=key,
		)
	elif provider == 'Google Gemini':
		if not key:
			raise ValueError(f"API key required. Set {config['env_key']} in .env or provide it in the UI")
		return ChatGoogle(model=model, api_key=key)
	elif provider == 'OpenAI':
		if not key:
			raise ValueError(f"API key required. Set {config['env_key']} in .env or provide it in the UI")
		return ChatOpenAI(model=model, api_key=key)
	else:
		raise ValueError(f"Unknown provider: {provider}")


def parse_agent_history(history_str: str) -> None:
	console = Console()

	# Split the content into sections based on ActionResult entries
	sections = history_str.split('ActionResult(')

	for i, section in enumerate(sections[1:], 1):  # Skip first empty section
		# Extract relevant information
		content = ''
		if 'extracted_content=' in section:
			content = section.split('extracted_content=')[1].split(',')[0].strip("'")

		if content:
			header = Text(f'Step {i}', style='bold blue')
			panel = Panel(content, title=header, border_style='blue')
			console.print(panel)
			console.print()

	return None


async def run_browser_task(
	task: str,
	provider: str,
	model: str,
	api_key: str,
	headless: bool = True,
) -> str:
	if not task.strip():
		return 'Please provide a task description'

	try:
		llm = get_llm(provider, model, api_key)
		agent = Agent(
			task=task,
			llm=llm,
		)
		result = await agent.run()
		return str(result)
	except Exception as e:
		return f'Error: {str(e)}'


def update_models(provider: str):
	"""Update model dropdown when provider changes."""
	models = PROVIDERS[provider]['models']
	description = PROVIDERS[provider]['description']
	env_key = PROVIDERS[provider]['env_key']
	
	# Check if API key is set in environment
	has_key = bool(os.getenv(env_key))
	key_status = f"✅ {env_key} found in .env" if has_key else f"⚠️ {env_key} not set - provide below or in .env"
	
	return (
		gr.update(choices=models, value=models[0]),  # Update model dropdown
		f"**{description}**\n\n{key_status}",  # Update description
	)


def create_ui():
	with gr.Blocks(title='Browser Use GUI') as interface:
		gr.Markdown('# 🌐 Browser Use Task Automation')
		gr.Markdown('*Multi-model support with OpenRouter, Google Gemini, OpenAI, and Browser Use*')

		with gr.Row():
			with gr.Column(scale=1):
				# Provider selection
				provider = gr.Dropdown(
					choices=list(PROVIDERS.keys()),
					value='Browser Use (Recommended)',
					label='🔧 LLM Provider',
				)
				
				# Provider description
				provider_info = gr.Markdown(
					f"**{PROVIDERS['Browser Use (Recommended)']['description']}**\n\n"
					f"{'✅' if os.getenv('BROWSER_USE_API_KEY') else '⚠️'} BROWSER_USE_API_KEY "
					f"{'found in .env' if os.getenv('BROWSER_USE_API_KEY') else 'not set'}"
				)
				
				# Model selection
				model = gr.Dropdown(
					choices=PROVIDERS['Browser Use (Recommended)']['models'],
					value='default',
					label='🤖 Model',
				)
				
				# Optional API key input
				api_key = gr.Textbox(
					label='🔑 API Key (optional - overrides .env)',
					placeholder='Leave empty to use .env key',
					type='password',
				)
				
				# Task input
				task = gr.Textbox(
					label='📝 Task Description',
					placeholder='E.g., Find flights from New York to London for next week',
					lines=4,
				)
				
				# Options
				headless = gr.Checkbox(label='🖥️ Run Headless (hide browser)', value=False)
				
				# Submit button
				submit_btn = gr.Button('🚀 Run Task', variant='primary', size='lg')

			with gr.Column(scale=1):
				output = gr.Textbox(
					label='📋 Output',
					lines=20,
					interactive=False,
				)

		# Update models when provider changes
		provider.change(
			fn=update_models,
			inputs=[provider],
			outputs=[model, provider_info],
		)

		# Run task
		submit_btn.click(
			fn=lambda *args: asyncio.run(run_browser_task(*args)),
			inputs=[task, provider, model, api_key, headless],
			outputs=output,
		)
		
		# Examples
		gr.Markdown('### 💡 Example Tasks')
		gr.Examples(
			examples=[
				['Find the number of stars on the browser-use GitHub repo'],
				['Search for the latest news about AI agents'],
				['Find the current price of Bitcoin'],
				['Look up the weather in San Francisco'],
			],
			inputs=[task],
		)

	return interface


if __name__ == '__main__':
	demo = create_ui()
	demo.launch(theme=gr.themes.Soft())
