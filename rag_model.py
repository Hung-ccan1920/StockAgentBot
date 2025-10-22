import json
import faiss
from sentence_transformers import SentenceTransformer

# Load a pre-trained model to create embeddings
model = SentenceTransformer('keepitreal/vietnamese-sbert')
FAISS_INDEX_FILE = 'rag_index.faiss'
ARTICLE_FILE = 'articles.json'

def create_rag_index():
    """
    Creates a FAISS index from a JSON file of articles.
    """
    with open(ARTICLE_FILE, 'r', encoding='utf-8') as f:
        articles = json.load(f)
        
    print(f"Loaded {len(articles)} articles from {ARTICLE_FILE}.")
    
    # Extract the content and create a list of article texts
    texts = [f"{article['title']}; {article['content']}; {article['ticker']}; {article['industry']}" for article in articles]
    
    print("Generating embeddings...")
    # Generate embeddings for the article texts
    embeddings = model.encode(texts, convert_to_tensor=True)
    embeddings_np = embeddings.cpu().numpy().astype('float32')
    
    # Create a FAISS index
    dimension = embeddings_np.shape[1]
    index = faiss.IndexFlatL2(dimension)
    index.add(embeddings_np)
    
    # Save the index to a file
    faiss.write_index(index, FAISS_INDEX_FILE)
    print(f"FAISS index created and saved to {FAISS_INDEX_FILE}.")

def retrieve_articles(query: str, top_k: int = 5) -> list:
    """
    Retrieves the most relevant articles for a given query.
    
    Args:
        query (str): The user's query.
        top_k (int): The number of top articles to retrieve.
        
    Returns:
        list: A list of the most relevant articles.
    """
    # Load the FAISS index and original articles
    index = faiss.read_index(FAISS_INDEX_FILE)

    with open(ARTICLE_FILE, 'r', encoding='utf-8') as f:
        articles_db = json.load(f)

    # 1. Convert the query into an embedding
    query_embedding = model.encode(query)
    query_embedding_np = query_embedding.reshape(1, -1).astype('float32')
    
    # 2. Search the FAISS index for similar embeddings
    distances, indices = index.search(query_embedding_np, top_k)
    
    # 3. Retrieve the articles corresponding to the indices
    retrieved_articles = [articles_db[i] for i in indices[0]]
    
    return retrieved_articles

# Chạy hàm để tạo chỉ mục
if __name__ == "__main__":
    create_rag_index()
    result = retrieve_articles("Phân tích cổ phiếu bất động sản")
    print(result)

