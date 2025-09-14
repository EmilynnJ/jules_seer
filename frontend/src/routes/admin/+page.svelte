<script lang="ts">
    import type { ActionData } from './$types';

    export let form: ActionData;
</script>

<div class="p-8">
    <h1 class="text-2xl font-bold">Admin - Create Reader</h1>

    <form method="POST" action="?/createReader" class="mt-4 space-y-4">
        <div>
            <label for="name" class="block">Name</label>
            <input type="text" name="name" id="name" class="border p-2 w-full" required />
        </div>
        <div>
            <label for="email" class="block">Email</label>
            <input type="email" name="email" id="email" class="border p-2 w-full" required />
        </div>
        <div>
            <label for="password" class="block">Password</label>
            <input type="password" name="password" id="password" class="border p-2 w-full" required />
        </div>
        <button type="submit" class="bg-blue-500 text-white px-4 py-2 rounded">Create Reader</button>
    </form>

    {#if form?.success}
        <p class="text-green-500 mt-4">Reader created successfully!</p>
    {/if}
    {#if form?.error}
        <p class="text-red-500 mt-4">{form.error}</p>
    {/if}
</div>
