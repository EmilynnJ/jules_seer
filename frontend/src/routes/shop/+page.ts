import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch }) => {
    const res = await fetch('/api/products');

    if (!res.ok) {
        return {
            products: [],
            error: "Could not load products."
        }
    }

    const products = await res.json();

    return {
        products
    };
};
