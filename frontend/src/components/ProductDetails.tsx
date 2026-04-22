import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import type { Product } from "../types/product";

const PRODUCTS_ENDPOINT = "/api/products";

function ProductDetails() {
  const { productId } = useParams();
  const [product, setProduct] = useState<Product | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  useEffect(() => {
    let isActive = true;

    const loadProduct = async () => {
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

        const id = Number(productId);
        const selected = data.find((item) => item.id === id) ?? null;

        if (isActive) {
          if (!selected) {
            setError("Product not found");
            setProduct(null);
          } else {
            setProduct(selected);
          }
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

    void loadProduct();

    return () => {
      isActive = false;
    };
  }, [productId]);
  const addToCart = async () => {
    if (!product) {
      return;
    }
    setActionMessage(null);
    try {
      console.log(product.id);
      const response = await fetch("/api/cart/items", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          user_id: 101,
          product_id: product.id,
          quantity: 1,
        }),
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(
          payload.detail ?? `Request failed with status ${response.status}`,
        );
      }
      setActionMessage(payload.status ?? "Product added to cart");
    } catch (err) {
      const message = err instanceof Error ? err.message : "Unknown error";
      setActionMessage(`Failed to add to cart: ${message}`);
    }
  };
  const sendAction = async (endpoint: "/api/orders" | "/api/add/cart") => {
    if (!product) {
      return;
    }

    setActionMessage(null);

    try {
      const response = await fetch(
        `${endpoint}?product_id=${product.id}&user_id=101`,
      );
      const payload = (await response.json()) as {
        status?: string;
        detail?: string;
      };

      if (!response.ok) {
        throw new Error(
          payload.detail ?? `Request failed with status ${response.status}`,
        );
      }

      setActionMessage(payload.status ?? "Action completed");
    } catch (err) {
      const message = err instanceof Error ? err.message : "Unknown error";
      setActionMessage(`Action failed: ${message}`);
    }
  };

  return (
    <main className="catalog-page">
      <header className="catalog-header">
        <p className="kicker">AI Commerce Platform</p>
        <h1>Product Details</h1>
        <p className="subtitle">Single product view with checkout actions</p>
      </header>

      {isLoading && <p className="state loading">Loading product...</p>}

      {!isLoading && error && (
        <section className="state error" role="alert">
          <h2>Unable to load product</h2>
          <p>{error}</p>
          <p className="hint">
            <Link to="/products">Back to products</Link>
          </p>
        </section>
      )}

      {!isLoading && !error && product && (
        <section className="details-card">
          <div className="details-media-wrap">
            <img
              src={product.image ?? product.images?.[0]}
              alt={product.title}
              className="details-image"
            />
          </div>

          <div className="details-body">
            <p className="category">{product.category}</p>
            <h2>{product.title}</h2>
            <p className="description details-description">
              {product.description}
            </p>

            <div className="details-meta-grid">
              <div>
                <span className="details-label">Brand</span>
                <p>{product.brand}</p>
              </div>
              <div>
                <span className="details-label">Rating</span>
                <p>{product.rating.toFixed(1)} / 5</p>
              </div>
              <div>
                <span className="details-label">Stock</span>
                <p>{product.stock} available</p>
              </div>
              <div>
                <span className="details-label">Price</span>
                <p className="price">${product.price.toFixed(2)}</p>
              </div>
            </div>

            <div className="details-actions">
              <button
                type="button"
                className="btn buy"
                onClick={() => void sendAction("/api/orders")}
              >
                Buy Now
              </button>
              <button
                type="button"
                className="btn cart"
                onClick={() => void addToCart()}
              >
                Add to Cart
              </button>
              <Link to="/products" className="btn ghost">
                Back to Products
              </Link>
            </div>

            {actionMessage && <p className="action-message">{actionMessage}</p>}
          </div>
        </section>
      )}
    </main>
  );
}

export default ProductDetails;
