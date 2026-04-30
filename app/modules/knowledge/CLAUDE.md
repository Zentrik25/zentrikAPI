# Knowledge Module

Business knowledge base: documents, FAQs, URLs, uploaded files. Provides context for AI reply generation via RAG (retrieval-augmented generation).

## Boundaries

- Owns: `knowledge_entries` table, `knowledge_embeddings` table
- Does NOT own: embedding generation (→ shared/clients), agent prompt assembly (→ agents)
- Depends on: tenants module, shared/clients for embedding API

## Files to Inspect First

1. `app/modules/knowledge/api/router.py`
2. `app/modules/knowledge/api/schemas.py`
3. `app/modules/knowledge/domain/models.py` — KnowledgeEntry ORM
4. `app/modules/knowledge/application/retrieval_service.py` — semantic search
5. `app/modules/knowledge/application/ingestion_service.py` — chunk + embed
6. `app/modules/knowledge/infrastructure/vector_store.py` — pgvector or Redis

## Local Rules

- Supported sources: text, file upload (PDF, TXT, DOCX), URL scrape.
- Chunk documents into ~500 token segments with overlap.
- Store embeddings via pgvector (preferred) or Redis.
- Retrieval returns top-N relevant chunks ordered by cosine similarity.
- All entries scoped to `tenant_id`.

## Test Commands

```bash
pytest app/modules/knowledge/tests/ -v
pytest --cov=app/modules/knowledge --cov-report=term
```

## Do Not Touch

- LLM prompt construction — agents module
- File storage/upload infrastructure — shared/utils
- Embedding API client — shared/clients
