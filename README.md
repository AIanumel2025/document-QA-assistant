# document-QA-assistant

In this repository I build a RAG pipeline for ingesting, indexing, and querying dense institutional documents (like NIST, NHS, or UK GOV policy).

Instead of reading hundreds of pages, this tool lets you ask plain-English questions and receive accurate, cited answers directly from your regulatory library.

### Process
---
The pipeline is built in five logical steps as follows:

* Ingestion Stage: We scan the PDF documents. Instead of taking its picture, we extract the actual text and preserve vital metadata (like the source document title and page number) so you always know where information came from.

* Embedding Stage: We chop the required document texts into manageable, overlapping "chunks" of text. We then turn these chunks into mathematical vectors (lists of numbers) that capture the meaning of the text, allowing the system to understand concepts even if the exact keywords don't match.

* Retrieval Stage: In this stage, the system searches the database for the most relevant sections of text when you ask a question. We use "metadata filtering" to make this accurate, for example, only searching within NHS documents if you are asking about health policy.

* Generation Stage: We feed the relevant chunks to a Large Language Model (LLM). The model is strictly instructed to answer only using the provided text and to cite the document and page number for every claim it makes.

* Evaluation Stage: To prevent the system from hallucinations, we use an automated 'judge' to verify that every answer is backed by the source material.

### Project Structure
---
```
document-QA-assistant/
├── data/
│   ├── raw/           # PDF files go in here
│   └── chunks/        # Automatically generated cache of text and vectors
├── src/
│   ├── ingest.py      # Extracts text and metadata from PDFs
│   ├── embed.py       # Turns text chunks into searchable vectors
│   ├── retrieve.py    # Finds the right information based on your question
│   ├── generate.py    # Generates a clear, cited answer
│   └── evaluate.py    # Verifies the accuracy of the system
├── tests/             # Scripts to verify each stage works as expected
├── .env               # Configuration (API keys, etc.)
└── requirements.txt   # List of tools and libraries needed
```

### Getting Started
---
* Setting up your Environment
 You create an `.env` file in the root directory and add your API keys:
`OPENAI_API_KEY=your_key_here`

* Install Dependencies
`pip install -r requirements.txt`

* Ingest Data
You drop your policy PDFs into the data/raw/ and run the ingestion script:
`python src/ingest.py`

* Persist and Query
We proceed through the scrips in order to build the vector database and begin querying the documents
