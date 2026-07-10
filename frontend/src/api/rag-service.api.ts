/**
 * RAG (Retrieval-Augmented Generation) API service
 */

export interface ADRDocument {
  title: string;
  status: string;
  decision_date: string;
  domain: string;
  content: string;
  adr_number?: number;
  tags?: string[];
}

export interface DesignPattern {
  name: string;
  pattern_type: string;
  file_path: string;
  line_number: number;
  content: string;
}

export interface TaskPlan {
  title: string;
  task_type: string;
  complexity: string;
  technologies: string[];
  content: string;
}

export interface ExternalKnowledge {
  title: string;
  category: string;
  source: string;
  tags: string[];
  content: string;
}

export interface RAGContext {
  adrs: ADRDocument[];
  patterns: DesignPattern[];
  past_plans: TaskPlan[];
  external_knowledge: ExternalKnowledge[];
}

export interface IndexingStatus {
  indexed: number;
  failed: number;
  status: 'pending' | 'in_progress' | 'completed' | 'failed';
  message?: string;
}

export interface CollectionStats {
  name: string;
  points_count: number;
  status: string;
}

export class RAGService {
  /**
   * Get architectural context for a planning query
   */
  static async getArchitecturalContext(query: string): Promise<RAGContext> {
    const response = await fetch('/api/rag/context', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ query }),
    });

    if (!response.ok) {
      throw new Error(`Failed to fetch architectural context: ${response.statusText}`);
    }

    return response.json();
  }

  /**
   * Search the RAG vector store
   */
  static async search(
    query: string,
    collection?: string,
    topK: number = 5
  ): Promise<RAGContext> {
    const params = new URLSearchParams({
      query,
      top_k: topK.toString(),
      ...(collection && { collection }),
    });

    const response = await fetch(`/api/rag/search?${params}`);

    if (!response.ok) {
      throw new Error(`RAG search failed: ${response.statusText}`);
    }

    return response.json();
  }

  /**
   * Trigger repository indexing
   */
  static async indexRepository(
    repoPath: string,
    sources: string[] = ['adr', 'codebase', 'plans']
  ): Promise<IndexingStatus> {
    const response = await fetch('/api/rag/index', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        repo_path: repoPath,
        sources,
      }),
    });

    if (!response.ok) {
      throw new Error(`Indexing failed: ${response.statusText}`);
    }

    return response.json();
  }

  /**
   * Get vector store statistics
   */
  static async getStats(): Promise<Record<string, CollectionStats>> {
    const response = await fetch('/api/rag/stats');

    if (!response.ok) {
      throw new Error(`Failed to fetch stats: ${response.statusText}`);
    }

    return response.json();
  }

  /**
   * Get RAG configuration status
   */
  static async getConfig(): Promise<{ enabled: boolean; configured: boolean }> {
    const response = await fetch('/api/rag/config');

    if (!response.ok) {
      throw new Error(`Failed to fetch config: ${response.statusText}`);
    }

    return response.json();
  }
}
