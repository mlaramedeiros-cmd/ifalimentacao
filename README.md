# AlimentaIF

Painel web acadêmico para acompanhar a distribuição da alimentação escolar. O projeto transforma a proposta do TCC em um protótipo funcional para cadastro de estudantes, registro de refeições por período, consulta de pendências e exportação de relatórios.

Requisitos: Python 3.10 ou superior.

## Recursos

- Cadastro de estudantes com validação e matrícula única.
- Acompanhamento de quatro períodos de refeição: café da manhã, lanche da manhã, almoço e lanche da tarde.
- Bloqueio de registros duplicados para o mesmo estudante, data e refeição.
- Indicadores de atendidos e pendentes, atividade recente e resumo diário.
- Consulta de datas anteriores e exportação de relatório CSV compatível com planilhas.
- Interface responsiva em português, construída com HTML, CSS e JavaScript.
- Persistência local em SQLite; os dados permanecem entre execuções.

## Executar no VS Code (Windows)

1. Abra a pasta `alimentacao_if` no VS Code.
2. No terminal integrado, crie e ative o ambiente virtual:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Instale a dependência:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Selecione `.venv` como interpretador Python usando `Python: Select Interpreter` na paleta de comandos.
5. Inicie o servidor com `Terminal > Run Task... > AlimentaIF: iniciar servidor` ou execute `python app.py`.
6. Abra `http://127.0.0.1:5000` no navegador.
7. Para validar as regras de negócio, execute `Terminal > Run Task... > AlimentaIF: executar testes`.

> Na primeira execução, o painel inclui alunos e refeições fictícios para demonstração. O banco é criado em `instance/alimentacao.sqlite3`. O arquivo do banco fica fora do controle de versão.

## Estrutura

```text
alimentacao_if/
├── app.py
├── requirements.txt
├── templates/
│   └── index.html
├── static/
│   ├── css/style.css
│   └── js/app.js
├── tests/test_app.py
└── .vscode/tasks.json
```

## Escopo e implantação

Este é um protótipo acadêmico local, não um sistema de produção. Ele não inclui autenticação, perfis de acesso, integração com sistemas escolares nem sincronização em rede. Antes de usar dados reais de estudantes ou implantá-lo em uma instituição, implemente controle de acesso, proteção de dados, backups e configuração de produção; não execute o servidor de desenvolvimento do Flask exposto à rede.
