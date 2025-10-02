# 🤖 JARVIS - Personal AI Assistant System

A comprehensive AI assistant system with deep research, coding, and task automation capabilities, designed for individual scale with minimal cost.

## 🏗️ Architecture

### Primary System
- **Router**: Gemini 2.0 Flash (multimodal input, real-time response)
- **Executor**: Claude Code Framework with SuperClaude integration
- **Memory**: ChromaDB embeddings + claude-self-reflect
- **Tools**: MCP servers for GitHub, browser automation, filesystem

### Backup System (Zero Cost)
- **Local LLM**: Ollama with DeepSeek-Coder-V2 (16B)
- **Fallback**: Automatic switching during outages/rate limits

## 🚀 Features

### Core Capabilities
- ✅ **Deep Research**: Multi-hop reasoning with quality scoring
- ✅ **Code Management**: Automated PR reviews and testing
- ✅ **Task Automation**: Web scraping, browser control, email notifications
- ✅ **Persistent Memory**: Codebase understanding with regular updates
- ✅ **Multimodal Input**: Voice, image, and text processing

### GitHub Integration
- Automated code reviews with comprehensive testing
- Codebase embeddings for semantic search
- PR stress testing before merge
- Continuous codebase analysis

## 📦 Installation

### Prerequisites
- Python 3.11+
- Node.js 18+ (for MCP servers)
- Git
- Docker (optional, for Redis)
- 16GB+ RAM (for local backup model)

### Quick Start

1. **Clone the repository**
```bash
git clone https://github.com/jackoatmonlinq/JARVIS.git
cd JARVIS
```

2. **Set up Python environment**
```bash
# Using uv (recommended)
uv venv
uv pip install -e .

# Or using pip
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -e .
```

3. **Configure environment**
```bash
cp .env.example .env
# Edit .env with your API keys
```

4. **Install Ollama (for backup system)**
```bash
# Windows
winget install Ollama.Ollama

# macOS
brew install ollama

# Linux
curl -fsSL https://ollama.com/install.sh | sh
```

5. **Pull the backup model**
```bash
ollama pull deepseek-coder-v2:16b
```

6. **Set up MCP servers in Cursor**
```bash
# Add to Cursor's MCP configuration
npm install -g @modelcontextprotocol/server-github
npm install -g @modelcontextprotocol/server-playwright
```

## 🔧 Configuration

### API Keys Required
- **Gemini API**: [Get free key](https://makersuite.google.com/app/apikey)
- **Anthropic API**: For Claude integration
- **GitHub Token**: For repository access
- **Gmail App Password**: For email notifications

### Optional Services
- **Redis**: For task queue (can use local file-based queue)
- **ChromaDB**: For embeddings (included in dependencies)

## 📖 Usage

### Starting the System
```bash
# Start main service
python -m jarvis.main

# Start backup service (runs automatically on fallback)
python -m jarvis.backup

# Start web interface (optional)
python -m jarvis.web
```

### Command Examples
```python
# Deep research
await jarvis.research("latest AI developments in code generation")

# Code review
await jarvis.review_pr(pull_number=123)

# Task automation
await jarvis.schedule_task("scrape news daily at 9am")

# Browser automation
await jarvis.automate_browser("fill out form on website.com")
```

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=jarvis

# Run specific test
pytest tests/test_research.py
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

## 🔗 Links

- [SuperClaude Framework](https://github.com/SuperClaude-Org/SuperClaude_Framework/)
- [claude-self-reflect](https://github.com/ramakay/claude-self-reflect)
- [MCP Servers](https://modelcontextprotocol.io/docs)
- [Ollama](https://ollama.com/)

## 🚧 Roadmap

- [ ] Voice input integration
- [ ] Advanced browser automation with computer vision
- [ ] Multi-agent collaboration system
- [ ] Local knowledge graph
- [ ] Plugin system for custom tools

## 💡 Architecture Decisions

- **Why Gemini as router?**: Free tier with 1500 req/min, native multimodal
- **Why ChromaDB?**: Local, efficient, no external dependencies
- **Why DeepSeek-Coder?**: Best code understanding for size, runs on 16GB RAM
- **Why MCP?**: Standardized tool protocol, easy integration with Cursor

## 🐛 Troubleshooting

### Common Issues

1. **Ollama not starting**: Ensure port 11434 is free
2. **ChromaDB errors**: Delete `./data/chroma` and restart
3. **Rate limits**: System automatically switches to backup
4. **Memory issues**: Reduce `MAX_CONCURRENT_TASKS` in .env

## 📊 Performance

- **Response time**: <2s for simple queries, <10s for deep research
- **Memory usage**: ~4GB idle, ~8GB active, +16GB for backup model
- **Concurrent tasks**: 5 default, configurable
- **Embedding updates**: Every hour, configurable

---

Built with ❤️ for developers who push boundaries
