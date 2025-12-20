'use client';

import { useEffect } from 'react';

/**
 * Bot Embed Component
 * 
 * Loads the bot embed script on client-side.
 * Configure via environment variables:
 * - NEXT_PUBLIC_BOT_API_URL: Bot service API URL (default: http://localhost:8386)
 * - NEXT_PUBLIC_BOT_SITE_ID: Site ID for bot service (default: catalog-001)
 */
export default function BotEmbed() {
    useEffect(() => {
        // Only load on client-side
        if (typeof window === 'undefined') {
            return;
        }

        const apiUrl = process.env.NEXT_PUBLIC_BOT_API_URL || 'http://localhost:8386';
        const siteId = process.env.NEXT_PUBLIC_BOT_SITE_ID || 'catalog-001';

        // Check if script already loaded
        if (document.querySelector(`script[src*="embed.js"]`)) {
            return;
        }

        // Create and load script
        const script = document.createElement('script');
        script.src = `${apiUrl}/embed.js`;
        script.setAttribute('data-site-id', siteId);
        script.setAttribute('data-api-url', apiUrl);
        script.async = true;
        script.defer = true;

        // Handle load
        script.onload = () => {
            console.log('Bot embed script loaded');
        };

        // Handle error
        script.onerror = () => {
            console.error('Failed to load bot embed script');
        };

        // Append to body
        document.body.appendChild(script);

        // Cleanup on unmount
        return () => {
            const existingScript = document.querySelector(`script[src*="embed.js"]`);
            if (existingScript) {
                existingScript.remove();
            }
        };
    }, []);

    return null; // This component doesn't render anything
}

