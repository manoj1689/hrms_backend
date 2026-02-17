import re
import logging
from bson import ObjectId
import numpy as np
from datetime import datetime
from typing import List

import tiktoken

# LangChain imports
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_mongodb import MongoDBAtlasVectorSearch
from langchain_core.documents import Document

from app.core.config import settings
from app.db.mongodb import get_resumes_collection, get_mongo_client

logger = logging.getLogger(__name__)

EMBEDDING_MODEL = "text-embedding-3-large"
EMBEDDING_COST_PER_1M_TOKENS = 0.13  # $0.13 per 1M tokens


def count_embedding_tokens(texts: List[str]) -> int:
    """Count tokens for embedding texts using tiktoken"""
    encoding = tiktoken.get_encoding("cl100k_base")
    return sum(len(encoding.encode(text)) for text in texts)


def calculate_embedding_cost(token_count: int) -> dict:
    """Calculate embedding cost from token count"""
    cost = (token_count / 1_000_000) * EMBEDDING_COST_PER_1M_TOKENS
    return {
        "model": EMBEDDING_MODEL,
        "total_tokens": token_count,
        "total_cost_usd": round(cost, 6),
    }


def get_embeddings_model():
    """Get LangChain OpenAI Embeddings instance"""
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY is not set in environment variables")
    return OpenAIEmbeddings(
        model="text-embedding-3-large",
        openai_api_key=settings.openai_api_key
    )


def get_vector_store():
    """Get MongoDB Atlas Vector Search instance"""
    client = get_mongo_client()
    collection = get_resumes_collection()
    embeddings = get_embeddings_model()

    return MongoDBAtlasVectorSearch(
        collection=collection,
        embedding=embeddings,
        index_name="vector_index",
        text_key="text",
        embedding_key="embedding"
    )


def load_documents(file_path: str) -> List[Document]:
    """
    Load documents from PDF or TXT files using LangChain loaders.
    """
    if file_path.endswith('.pdf'):
        loader = PyPDFLoader(file_path)
    elif file_path.endswith('.txt'):
        loader = TextLoader(file_path)
    else:
        raise ValueError(f"Unsupported file type. Only .pdf and .txt are supported.")

    documents = loader.load()
    return documents


def chunk_documents(documents: List[Document], chunk_size: int = 1000, chunk_overlap: int = 200) -> List[Document]:
    """
    Split documents into smaller chunks using RecursiveCharacterTextSplitter.
    """
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", " ", ""]
    )

    chunks = text_splitter.split_documents(documents)
    return chunks


def save_resume_with_embeddings(
    file_path: str,
    filename: str,
    user_id: str,
    candidate_id: str
):
    """
    Save resume with embeddings using LangChain and MongoDB Atlas Vector Search.
    Replaces existing resume if one exists for the same candidate.
    """
    resumes_collection = get_resumes_collection()

    # 1️⃣ Delete any existing resume chunks for this candidate (replace, not duplicate)
    existing_count = resumes_collection.count_documents({"candidateId": candidate_id})
    if existing_count > 0:
        resumes_collection.delete_many({"candidateId": candidate_id})
        logger.info(f"Replaced {existing_count} existing chunks for candidate {candidate_id}")

    # 2️⃣ Load and chunk documents using LangChain
    documents = load_documents(file_path)
    chunks = chunk_documents(documents, chunk_size=1000, chunk_overlap=200)

    # 3️⃣ Extract candidate info from the full text
    full_text = "\n".join([doc.page_content for doc in documents])
    candidate_info = extract_name_email(full_text)
    name = candidate_info.get("name")
    email = candidate_info.get("email")

    # 4️⃣ Add metadata to each chunk
    for chunk in chunks:
        chunk.metadata.update({
            "filename": filename,
            "userId": user_id,
            "candidateId": candidate_id,
            "name": name,
            "email": email,
            "uploaded_at": datetime.utcnow().isoformat()
        })

    # 5️⃣ Get vector store and add documents
    vector_store = get_vector_store()
    texts = [chunk.page_content for chunk in chunks]
    metadatas = [chunk.metadata for chunk in chunks]

    # Add to MongoDB Atlas Vector Store
    ids = vector_store.add_texts(texts=texts, metadatas=metadatas)

    print(f"✅ Saved '{filename}' for candidate {candidate_id} with {len(chunks)} chunks. Name: {name}, Email: {email}")
    return ids[0] if ids else None


def save_resume_with_embeddings_from_text(
    filename: str,
    resume_text: str,
    user_id: str,
    candidate_id: str = None,
    email: str = None,
):
    """
    Save resume with embeddings from text content.
    Deduplicates by email (preferred) or candidateId.
    """
    resumes_collection = get_resumes_collection()

    # 1️⃣ Check and replace any existing resume chunks (dedup by email or candidateId)
    was_replaced = False
    if email:
        existing_count = resumes_collection.count_documents({"email": email})
        if existing_count > 0:
            resumes_collection.delete_many({"email": email})
            was_replaced = True
            logger.info(f"Replaced {existing_count} existing chunks for email {email}")
    elif candidate_id:
        existing_count = resumes_collection.count_documents({"candidateId": candidate_id})
        if existing_count > 0:
            resumes_collection.delete_many({"candidateId": candidate_id})
            was_replaced = True
            logger.info(f"Replaced {existing_count} existing chunks for candidate {candidate_id}")

    # 2️⃣ Extract candidate info from text
    candidate_info = extract_name_email(resume_text)
    name = candidate_info.get("name")
    extracted_email = candidate_info.get("email")
    final_email = email or extracted_email

    # 3️⃣ Create a Document and chunk it
    document = Document(page_content=resume_text, metadata={})
    chunks = chunk_documents([document], chunk_size=1000, chunk_overlap=200)

    # 4️⃣ Add metadata to each chunk
    for chunk in chunks:
        chunk.metadata.update({
            "filename": filename,
            "userId": user_id,
            "candidateId": candidate_id or "",
            "name": name,
            "email": final_email,
            "uploaded_at": datetime.utcnow().isoformat()
        })

    # 5️⃣ Get vector store and add documents
    vector_store = get_vector_store()
    texts = [chunk.page_content for chunk in chunks]
    metadatas = [chunk.metadata for chunk in chunks]

    # Count tokens and calculate cost before embedding
    token_count = count_embedding_tokens(texts)
    embedding_usage = calculate_embedding_cost(token_count)
    embedding_usage["num_chunks"] = len(chunks)

    logger.info(
        f"Embedding Usage - Model: {EMBEDDING_MODEL}, "
        f"Chunks: {len(chunks)}, Tokens: {token_count}, "
        f"Cost: ${embedding_usage['total_cost_usd']}"
    )

    # Add to MongoDB Atlas Vector Store
    ids = vector_store.add_texts(texts=texts, metadatas=metadatas)

    logger.info(f"Saved '{filename}' for candidate {candidate_id} with {len(chunks)} chunks. Name: {name}, Email: {email}")
    embedding_usage["was_replaced"] = was_replaced
    return ids[0] if ids else None, embedding_usage


def update_resume_candidate_id(email: str, candidate_id: str) -> int:
    """
    Update candidateId for all resume chunks matching the given email.
    Called after PostgreSQL candidate creation to link MongoDB chunks.
    """
    resumes_collection = get_resumes_collection()
    result = resumes_collection.update_many(
        {"email": email},
        {"$set": {"candidateId": candidate_id}}
    )
    logger.info(f"Updated {result.modified_count} chunks for email {email} with candidateId {candidate_id}")
    return result.modified_count


def similarity_search_resumes(query: str, user_id: str = None, k: int = 10):
    """
    Perform similarity search on resumes using MongoDB Atlas Vector Search.

    Args:
        query: The search query text
        user_id: Optional user ID to filter results
        k: Number of results to return

    Returns:
        List of matching documents with scores
    """
    vector_store = get_vector_store()

    # Build filter if user_id provided
    filter_dict = {"userId": user_id} if user_id else {}

    # Perform similarity search
    if filter_dict:
        results = vector_store.similarity_search_with_score(
            query=query,
            k=k,
            pre_filter=filter_dict
        )
    else:
        results = vector_store.similarity_search_with_score(query=query, k=k)

    # Format results
    formatted_results = []
    for doc, score in results:
        formatted_results.append({
            "text": doc.page_content,
            "score": float(score),
            "metadata": doc.metadata
        })

    return formatted_results


def get_resume_text_by_candidate_id(candidate_id: str) -> dict:
    """
    Fetch all resume chunks for a candidate and combine into a single string.
    Returns a dict with 'text', 'filename', and other metadata.
    """
    resumes_collection = get_resumes_collection()

    # Find all chunks for this candidate
    chunks = list(resumes_collection.find({"candidateId": candidate_id}))

    if not chunks:
        raise ValueError(f"No resume found for candidateId: {candidate_id}")

    # Combine all chunk texts
    combined_text = "\n".join(chunk.get("text", "") for chunk in chunks)

    # Get metadata from first chunk
    first_chunk = chunks[0]
    return {
        "text": combined_text,
        "filename": first_chunk.get("filename", "unknown.pdf"),
        "name": first_chunk.get("name"),
        "email": first_chunk.get("email"),
        "userId": first_chunk.get("userId")
    }

def extract_name_email(text: str):
    """
    Extracts candidate name and email from resume text.

    Args:
        text (str): The full text extracted from a resume.

    Returns:
        dict: { "name": str or None, "email": str or None }
    """

    # --- Extract email using regex ---
    email_pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
    email_match = re.search(email_pattern, text)
    email = email_match.group(0) if email_match else None

    # --- Try to extract name from the top lines ---
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    possible_name = None

    if lines:
        # Check first 3 lines for name-like patterns
        for line in lines[:5]:
            # Heuristic: likely a name if it has 2 words, both starting with uppercase letters
            if re.match(r"^[A-Z][a-z]+\s[A-Z][a-z]+", line):
                possible_name = line
                break

    # Fallback if no name found
    if not possible_name and email:
        # Derive name from email username part
        username = email.split("@")[0]
        username = username.replace(".", " ").replace("_", " ")
        possible_name = username.title()

    return {
        "name": possible_name,
        "email": email
    }





def delete_resumes_by_candidate_id(candidate_id: str):
    """
    Delete all resume documents belonging to a given candidate from MongoDB Atlas Vector Store.

    Args:
        candidate_id (str): The candidate ID whose resumes should be deleted.

    Returns:
        dict: A dictionary with deletion status and message.
    """
    resumes_collection = get_resumes_collection()

    # Validate candidate_id
    if not candidate_id:
        raise ValueError("candidate_id is required")

    # Delete all documents with this candidateId in metadata
    result = resumes_collection.delete_many({"candidateId": candidate_id})

    if result.deleted_count == 0:
        return {
            "status": "not_found",
            "message": f"No resumes found for candidateId: {candidate_id}"
        }

    print(f"🗑️ Successfully deleted {result.deleted_count} resume chunks for candidate {candidate_id}")
    return {
        "status": "success",
        "message": f"Deleted {result.deleted_count} resume chunks for candidate {candidate_id}."
    }
