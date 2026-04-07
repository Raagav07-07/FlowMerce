export type Product = {
  id: number;
  title: string;
  description: string;
  category: string;
  brand: string;
  price: number;
  rating: number;
  stock: number;
  image?: string;
  images?: string[];
};
