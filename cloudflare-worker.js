/**
 * Cloudflare Worker: Caching Proxy for AutoscaleWP
 * 
 * Deploys to workers.dev or your custom domain.
 * Adds aggressive edge caching for the landing page and API responses.
 */

const ORIGIN = 'https://autoscalewp-agent.fly.dev';

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const cache = caches.default;
    
    // Clone request with origin URL
    const originUrl = new URL(url.pathname + url.search, ORIGIN);
    const originRequest = new Request(originUrl, request);
    
    // Try cache first for GET requests
    if (request.method === 'GET') {
      const cached = await cache.match(originRequest);
      if (cached) {
        const response = new Response(cached.body, cached);
        response.headers.set('CF-Cache-Status', 'HIT');
        response.headers.set('X-AutoscaleWP-Edge', 'cloudflare');
        return response;
      }
    }
    
    // Fetch from origin
    let response = await fetch(originRequest);
    
    // Add cache headers
    response = new Response(response.body, response);
    
    if (request.method === 'GET') {
      // Landing page: cache 5 minutes at edge
      if (url.pathname === '/') {
        response.headers.set('Cache-Control', 'public, max-age=300');
        ctx.waitUntil(cache.put(originRequest, response.clone()));
      }
      // Static assets: cache 1 hour
      if (url.pathname.startsWith('/static/')) {
        response.headers.set('Cache-Control', 'public, max-age=3600');
        ctx.waitUntil(cache.put(originRequest, response.clone()));
      }
      // API health: cache 10 seconds
      if (url.pathname === '/health') {
        response.headers.set('Cache-Control', 'public, max-age=10');
        ctx.waitUntil(cache.put(originRequest, response.clone()));
      }
    }
    
    response.headers.set('X-AutoscaleWP-Edge', 'cloudflare');
    response.headers.set('CF-Cache-Status', 'MISS');
    
    return response;
  }
};
