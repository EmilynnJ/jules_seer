import type { PageServerLoad } from './$types';

const buildGuide = {
  images: {
    backgroundImage: "https://i.postimg.cc/sXdsKGTK/DALL-E-2025-06-06-14-36-29-A-vivid-ethereal-background-image-designed-for-a-psychic-reading-app.webp",
    homePageHeroImage: "https://i.postimg.cc/tRLSgCPb/HERO-IMAGE-1.jpg",
  }
};

export const load: PageServerLoad = async ({ fetch }) => {
    const res = await fetch('/api/readers/online');

    const onlineReaders = res.ok ? await res.json() : [];

    return {
        onlineReaders,
        images: buildGuide.images
    };
};
