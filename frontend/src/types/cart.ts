import type { Product } from "./product";
export type CartItem = {
    product_id: number;
    quantity: number;
    line_total: number;
    product:Product;
    item_count:number;
};

export type CartResponse = {
    user_id: number;
    items: CartItem[];
    subtotal: number;
    item_count:number;
    total_items: number;
}