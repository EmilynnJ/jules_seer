<script lang="ts">
	import { onMount } from 'svelte';
	import type { PageData } from './$types';
	import { getToken } from 'svelte-clerk/client';

	export let data: PageData;

	let localVideo: HTMLVideoElement;
	let remoteVideo: HTMLVideoElement;
	let peerConnection: RTCPeerConnection;
	let localStream: MediaStream;
	let ws: WebSocket;
	let iceServers: any[] = [];

	onMount(async () => {
		const token = await getToken();
		if (!token) {
			alert('You must be signed in to start a reading.');
			return;
		}

		// Fetch ICE servers
		const res = await fetch('/api/webrtc/ice-servers', {
			headers: {
				'Authorization': `Bearer ${token}`
			}
		});
		if (res.ok) {
			iceServers = await res.json();
		} else {
			console.error('Failed to fetch ICE servers');
			iceServers = [
				{ urls: 'stun:stun.l.google.com:19302' },
				{ urls: 'stun:stun1.l.google.com:19302' },
			];
		}


		// 1. Get user media
		try {
			localStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
			localVideo.srcObject = localStream;
		} catch (error) {
			console.error('Error accessing media devices.', error);
			alert('Could not access camera and microphone. Please check permissions.');
			return;
		}

		// 2. Establish WebSocket connection
		const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
		const host = window.location.host;
		const wsUrl = `${protocol}//${host}/api/ws/${data.sessionId}`;
		ws = new WebSocket(wsUrl);

		ws.onopen = () => {
			console.log('WebSocket connection established');
			createPeerConnection();

			if (data.currentUser?.role === 'client') {
				peerConnection.createOffer()
					.then(offer => peerConnection.setLocalDescription(offer))
					.then(() => {
						ws.send(JSON.stringify({ type: 'offer', sdp: peerConnection.localDescription }));
					});
			}
		};

		ws.onmessage = event => {
			const message = JSON.parse(event.data);
			console.log('Received message:', message);

			if (message.type === 'offer' && data.currentUser?.role === 'reader') {
				peerConnection.setRemoteDescription(new RTCSessionDescription(message.sdp))
					.then(() => peerConnection.createAnswer())
					.then(answer => peerConnection.setLocalDescription(answer))
					.then(() => {
						ws.send(JSON.stringify({ type: 'answer', sdp: peerConnection.localDescription }));
					});
			} else if (message.type === 'answer') {
				peerConnection.setRemoteDescription(new RTCSessionDescription(message.sdp));
			} else if (message.type === 'candidate') {
				peerConnection.addIceCandidate(new RTCIceCandidate(message.candidate));
			} else if (message.type === 'end_session') {
				alert(`Session ended: ${message.reason}`);
				peerConnection.close();
				ws.close();
			}
		};

		ws.onclose = () => {
			console.log('WebSocket connection closed');
		};

		ws.onerror = error => {
			console.error('WebSocket error:', error);
		};

		const createPeerConnection = () => {
			peerConnection = new RTCPeerConnection({ iceServers });

			localStream.getTracks().forEach(track => {
				peerConnection.addTrack(track, localStream);
			});

			peerConnection.ontrack = event => {
				remoteVideo.srcObject = event.streams[0];
			};

			peerConnection.onicecandidate = event => {
				if (event.candidate) {
					ws.send(JSON.stringify({ type: 'candidate', candidate: event.candidate }));
				}
			};
		};
	});
</script>

<div class="p-8">
	<h1 class="text-2xl font-bold">Reading Session: {data.sessionId}</h1>
	<div class="grid grid-cols-2 gap-4 mt-4">
		<div>
			<h2 class="text-xl">You</h2>
			<video bind:this={localVideo} autoplay muted playsinline class="w-full h-auto bg-black"></video>
		</div>
		<div>
			<h2 class="text-xl">Remote</h2>
			<video bind:this={remoteVideo} autoplay playsinline class="w-full h-auto bg-black"></video>
		</div>
	</div>
</div>
