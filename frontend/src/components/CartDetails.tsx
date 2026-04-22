import { useState, useEffect, useMemo } from "react";
import { Link } from "react-router-dom";
import type { CartResponse } from "../types/cart";

export default function CartDetails() {
  const [cart, setCart] = useState<CartResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadCart = async () => {
    try {
      setIsLoading(true);
      setError(null);
      const response = await fetch("/api/cart?user_id=101");
      if (!response.ok) {
        throw new Error(`Request failed with status ${response.status}`);
      }
      const data = (await response.json()) as CartResponse;
      setCart(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void loadCart();
  }, []);

  const subtotal = useMemo(() => {
    if (!cart) return 0;
    return cart.items.reduce((sum, item) => sum + item.line_total, 0);
  }, [cart]);
  const removeItem = async (productId: number) => {
    await fetch("/api/cart/items/" + productId + "?user_id=101", {
      method: "DELETE",
    });
    await loadCart();
  };

  if (isLoading)
    return (
      <main className="catalog-page">
        <p>Loading cart...</p>
      </main>
    );
  if (error)
    return (
      <main className="catalog-page">
        <p>{error}</p>
      </main>
    );

  return (
    <main className="catalog-page">
      <header className="catalog-header">
        <h1>Your Cart</h1>
        <p className="subtitle">User 101</p>
      </header>

      {!cart || cart.items.length === 0 ? (
        <section className="state">
          <h2>Cart is empty</h2>
          <Link to="/products" className="btn ghost">
            Browse products
          </Link>
        </section>
      ) : (
        <section
          className="details-card"
          style={{ gridTemplateColumns: "1fr" }}
        >
          {cart.items.map((item) => (
            <article
              key={item.product_id}
              className="product-card"
              style={{ flexDirection: "row" }}
            >
              <img
                src={item.product.image ?? item.product.images?.[0]}
                alt={item.product.title}
                className="product-image"
                style={{ width: 120, aspectRatio: "1 / 1" }}
              />
              <div className="product-body" style={{ flex: 1 }}>
                <h2>{item.product.title}</h2>
                <p>Qty: {item.quantity}</p>
                <p>Line total: ${item.line_total.toFixed(2)}</p>
                <button
                  className="btn ghost"
                  onClick={() => void removeItem(item.product_id)}
                >
                  Remove
                </button>
              </div>
            </article>
          ))}

          <div className="details-meta-grid">
            <div>
              <span className="details-label">Items</span>
              <p>{cart.item_count}</p>
            </div>
            <div>
              <span className="details-label">Subtotal</span>
              <p className="price">${subtotal.toFixed(2)}</p>
            </div>
          </div>
        </section>
      )}
    </main>
  );
}
