import { useEffect, useMemo, useState } from "react";

import { Link, useNavigate } from "react-router-dom";

import type { Product } from "../types/product";

const PRODUCTS_ENDPOINT = "/api/products";

function ProductList() {
  const [products, setProducts] = useState<Product[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();
  useEffect(() => {
    let isActive = true;

    const loadProducts = async () => {
      try {
        setIsLoading(true);
        setError(null);

        const response = await fetch(PRODUCTS_ENDPOINT);
        if (!response.ok) {
          throw new Error(`Request failed with status ${response.status}`);
        }

        const data = (await response.json()) as Product[];
        if (!Array.isArray(data)) {
          throw new Error("Unexpected response format");
        }

        if (isActive) {
          setProducts(data);
        }
      } catch (err) {
        if (isActive) {
          const message = err instanceof Error ? err.message : "Unknown error";
          setError(message);
        }
      } finally {
        if (isActive) {
          setIsLoading(false);
        }
      }
    };

    void loadProducts();

    return () => {
      isActive = false;
    };
  }, []);

  const productCount = useMemo(() => products.length, [products]);

  return (
    <main className="catalog-page">
      <header className="catalog-header">
        <p className="kicker">AI Commerce Platform</p>
        <h1>Product Catalog</h1>
        <p className="subtitle">
          Live from the backend endpoint: /api/products
        </p>
        <div className="catalog-actions">
          <button
            className="btn buy"
            onClick={() => navigate("/recommendations")}
          >
            Recommendations
          </button>
          <button className="btn cart" onClick={() => navigate("/cart")}>
            Cart
          </button>
        </div>
      </header>

      {isLoading && <p className="state loading">Loading products...</p>}

      {!isLoading && error && (
        <section className="state error" role="alert">
          <h2>Could not load products</h2>
          <p>{error}</p>
          <p className="hint">
            Make sure backend is running and /api/products is reachable.
          </p>
        </section>
      )}

      {!isLoading && !error && (
        <>
          <p className="count">{productCount} products found</p>
          <section className="product-grid" aria-label="Products">
            {products.map((product) => {
              const imageUrl = product.image ?? product.images?.[0];

              return (
                <Link
                  key={product.id}
                  to={`/products/${product.id}`}
                  className="product-card"
                >
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={product.title}
                      className="product-image"
                      loading="lazy"
                    />
                  ) : (
                    <div
                      className="product-image placeholder"
                      aria-hidden="true"
                    >
                      No image
                    </div>
                  )}

                  <div className="product-body">
                    <p className="category">{product.category}</p>
                    <h2>{product.title}</h2>
                    <p className="description">{product.description}</p>

                    <div className="meta-row">
                      <span className="price">${product.price.toFixed(2)}</span>
                      <span className="rating">
                        {product.rating.toFixed(1)} / 5
                      </span>
                    </div>

                    <div className="meta-row">
                      <span>{product.brand}</span>
                      <span>{product.stock} in stock</span>
                    </div>
                  </div>
                </Link>
              );
            })}
          </section>
        </>
      )}
    </main>
  );
}

export default ProductList;
