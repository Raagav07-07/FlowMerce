import { useCallback, useEffect, useState } from "react";

import type { Recommendation } from "../types/recommendation";

const RECOMMENDATIONS_ENDPOINT = "/api/recommendations?user_id=101";

type RecommendationsResponse = {
  user_id: number;
  recommendations: Recommendation[];
  status?: string;
  updated_at?: string;
  context?: {
    cart_value?: number;
    cart_items?: number;
    recent_actions?: string[];
    items_in_cart?: string[];
  };
};

function Recommendations() {
  const [data, setData] = useState<RecommendationsResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRecommendations = useCallback(async () => {
    try {
      setIsLoading(true);
      setError(null);

      const response = await fetch(RECOMMENDATIONS_ENDPOINT);
      if (!response.ok) {
        throw new Error(`Request failed with status ${response.status}`);
      }

      const payload = (await response.json()) as RecommendationsResponse;
      setData(payload);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Unknown error";
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRecommendations();
  }, [loadRecommendations]);

  const recommendations = data?.recommendations ?? [];

  return (
    <main className="catalog-page">
      <header className="catalog-header">
        <p className="kicker">AI Commerce Platform</p>
        <h1>Recommendations</h1>
        <p className="subtitle">
          Live from the recommender agent stream: /api/recommendations
        </p>
        <div className="recommendations-actions">
          <button
            className="btn buy"
            onClick={() => void loadRecommendations()}
          >
            Refresh
          </button>
          {data?.updated_at && (
            <span className="recommendations-timestamp">
              Updated {new Date(data.updated_at).toLocaleString()}
            </span>
          )}
        </div>
      </header>

      {isLoading && <p className="state loading">Loading recommendations...</p>}

      {!isLoading && error && (
        <section className="state error" role="alert">
          <h2>Could not load recommendations</h2>
          <p>{error}</p>
          <p className="hint">
            Make sure the agent worker and Kafka are running.
          </p>
        </section>
      )}

      {!isLoading && !error && recommendations.length === 0 && (
        <section className="state" aria-live="polite">
          <h2>No recommendations yet</h2>
          <p>Trigger a recommendation by adding items to the cart.</p>
        </section>
      )}

      {!isLoading && !error && recommendations.length > 0 && (
        <section className="recommendations-grid" aria-label="Recommendations">
          {recommendations.map((item, index) => (
            <article
              key={`${item.name}-${item.category}-${index}`}
              className="recommendation-card"
            >
              <p className="category">{item.category}</p>
              <h2>{item.name}</h2>
              <div className="recommendation-meta">
                <span className="price">${item.price.toFixed(2)}</span>
                <span className="pill">Recommended</span>
              </div>
            </article>
          ))}
        </section>
      )}

      {!isLoading && !error && data?.context && (
        <section className="recommendations-context">
          <h2>Context Snapshot</h2>
          <div className="context-grid">
            <div>
              <span className="details-label">Cart Value</span>
              <p>${(data.context.cart_value ?? 0).toFixed(2)}</p>
            </div>
            <div>
              <span className="details-label">Cart Items</span>
              <p>{data.context.cart_items ?? 0}</p>
            </div>
            <div>
              <span className="details-label">Recent Actions</span>
              <p>{data.context.recent_actions?.join(", ") || "-"}</p>
            </div>
            <div>
              <span className="details-label">Items in Cart</span>
              <p>{data.context.items_in_cart?.join(", ") || "-"}</p>
            </div>
          </div>
        </section>
      )}
    </main>
  );
}

export default Recommendations;
