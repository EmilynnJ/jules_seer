<script lang="ts">
  import { SignedIn, SignedOut, SignInButton, UserButton } from 'svelte-clerk';
  import { goto } from '$app/navigation';
  import { getToken } from 'svelte-clerk/client';
  import type { PageData } from './$types';

  export let data: PageData;

  async function requestReading(readerId: number) {
    const token = await getToken();
    if (!token) {
        alert('You must be signed in to request a reading.');
        return;
    }

    const res = await fetch('/api/readings', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ reader_id: readerId })
    });

    if (res.ok) {
        const session = await res.json();
        goto(`/reading/${session.id}/wait`);
    } else {
        alert('Failed to request reading.');
    }
  }
</script>

<div class="min-h-screen bg-cover bg-center" style="background-image: url('{data.images.backgroundImage}')">
    <div class="p-8 bg-black bg-opacity-50 min-h-screen">
        <header class="text-center">
            <h1 class="text-7xl font-alex-brush text-soul-pink">SoulSeer</h1>
            <img src={data.images.homePageHeroImage} alt="Hero" class="mx-auto my-8 w-full max-w-2xl rounded-lg shadow-lg" />
            <p class="text-3xl font-playfair-display">A Community of Gifted Psychics</p>
        </header>

        <div class="mt-8 text-center">
            <SignedIn>
              <p>Welcome! You are signed in.</p>
              <div class="mt-2 flex items-center justify-center gap-4">
                <UserButton afterSignOutUrl="/" />
                <a href="/profile" class="text-soul-pink hover:underline">View Profile</a>
                <a href="/dashboard/client" class="text-soul-pink hover:underline">Client Dashboard</a>
                <a href="/dashboard/reader" class="text-soul-pink hover:underline">Reader Dashboard</a>
                <a href="/shop" class="text-soul-pink hover:underline">Shop</a>
              </div>
            </SignedIn>
            <SignedOut>
              <p>You are not signed in.</p>
              <div class="mt-2">
                <SignInButton mode="modal" />
              </div>
            </SignedOut>
        </div>

        <div class="mt-8 max-w-4xl mx-auto">
            <h2 class="text-2xl font-bold text-center">Online Readers</h2>
            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 mt-4">
                {#each data.onlineReaders as reader}
                    <div class="border rounded-lg p-4 text-center">
                        <h3 class="text-xl font-bold">{reader.name}</h3>
                        <p class="text-gray-400">{reader.reader_profile?.bio}</p>
                        <p class="text-lg font-bold mt-2">${reader.reader_profile?.per_minute_rate.toFixed(2)} / min</p>
                        <button on:click={() => requestReading(reader.id)} class="mt-4 bg-soul-pink text-white px-4 py-2 rounded">
                            Request Reading
                        </button>
                    </div>
                {/each}
            </div>
            {#if data.onlineReaders.length === 0}
                <p class="text-center mt-4">No readers are currently online.</p>
            {/if}
        </div>
    </div>
</div>
