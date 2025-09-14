<script lang="ts">
	import { ClerkProvider } from 'svelte-clerk';
	import '../app.css';
    import type { Snippet } from 'svelte';
	import type { LayoutData } from './$types';

    const { children, ...rest }: { children: Snippet } & LayoutData = $props();
</script>

<ClerkProvider {...rest}>
	{@render children()}
</ClerkProvider>
