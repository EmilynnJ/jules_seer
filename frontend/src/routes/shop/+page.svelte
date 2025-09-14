<script lang="ts">
    import type { PageData } from './$types';
    import { loadStripe } from '@stripe/stripe-js';
    import { onMount } from 'svelte';
    import { getToken } from 'svelte-clerk/client';

    export let data: PageData;

    let stripe: any;

    onMount(async () => {
        stripe = await loadStripe(import.meta.env.VITE_STRIPE_PUBLIC_KEY);
    });

    async function buyNow(productId: number) {
        const token = await getToken();
        if (!token) {
            alert('You must be signed in to purchase items.');
            return;
        }

        const res = await fetch('/api/checkout', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({ product_id: productId, quantity: 1 })
        });

        if (res.ok) {
            const session = await res.json();
            await stripe.redirectToCheckout({ sessionId: session.id });
        } else {
            alert('Failed to start checkout session.');
        }
    }
</script>

<div class="p-8">
    <h1 class="text-2xl font-bold">Shop</h1>
    {#if data.products && data.products.length > 0}
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 mt-4">
            {#each data.products as product}
                <div class="border rounded-lg p-4 flex flex-col">
                    <img src={product.image_url} alt={product.name} class="w-full h-48 object-cover mb-4" />
                    <h2 class="text-xl font-bold">{product.name}</h2>
                    <p class="text-gray-600 flex-grow">{product.description}</p>
                    <p class="text-lg font-bold mt-4">${(product.price / 100).toFixed(2)}</p>
                    <button on:click={() => buyNow(product.id)} class="mt-4 bg-green-500 text-white px-4 py-2 rounded">
                        Buy Now
                    </button>
                </div>
            {/each}
        </div>
    {:else if data.error}
        <p class="text-red-500">{data.error}</p>
    {:else}
        <p>No products found.</p>
    {/if}
</div>
