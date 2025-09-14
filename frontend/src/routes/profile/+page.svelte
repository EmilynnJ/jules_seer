<script lang="ts">
    import type { PageData } from './$types';

    export let data: PageData;
</script>

<div class="p-8">
    <h1 class="text-2xl font-bold">Profile</h1>
    {#if data.user}
        <div class="mt-4">
            <p><strong>Name:</strong> {data.user.name}</p>
            <p><strong>Email:</strong> {data.user.email}</p>
            <p><strong>Role:</strong> {data.user.role}</p>
        </div>
    {:else if data.error}
        <p class="text-red-500">{data.error}</p>
    {/if}
</div>
