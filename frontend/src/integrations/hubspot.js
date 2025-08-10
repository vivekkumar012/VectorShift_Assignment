// hubspot.js - HubSpot Integration Frontend

class HubSpotIntegration {
    constructor() {
        this.name = 'HubSpot';
        this.id = 'hubspot';
        this.baseUrl = '/integrations/hubspot';
        this.isConnected = false;
        this.credentials = null;
    }

    /**
     * Initialize the HubSpot integration
     */
    async initialize() {
        try {
            // Check if user already has credentials
            const credentials = await this.getCredentials();
            if (credentials) {
                this.isConnected = true;
                this.credentials = credentials;
                this.updateUI();
            }
        } catch (error) {
            console.error('Error initializing HubSpot integration:', error);
        }
    }

    /**
     * Start the OAuth authorization flow
     */
    async authorize() {
        try {
            const userId = this.getCurrentUserId();
            const orgId = this.getCurrentOrgId();

            const formData = new FormData();
            formData.append('user_id', userId);
            formData.append('org_id', orgId);

            const response = await fetch(`${this.baseUrl}/authorize`, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                throw new Error(`Authorization request failed: ${response.statusText}`);
            }

            const data = await response.json();

            // Redirect to HubSpot authorization page
            if (data.auth_url) {
                window.location.href = data.auth_url;
            } else {
                throw new Error('No authorization URL received');
            }
        } catch (error) {
            console.error('Error during authorization:', error);
            this.showError('Failed to start authorization process');
        }
    }

    /**
     * Handle OAuth callback (called when user returns from HubSpot)
     */
    async handleCallback(urlParams) {
        try {
            const code = urlParams.get('code');
            const state = urlParams.get('state');
            const error = urlParams.get('error');

            if (error) {
                throw new Error(`OAuth error: ${error}`);
            }

            if (!code || !state) {
                throw new Error('Missing authorization code or state');
            }

            // The backend should handle the actual token exchange
            // This would typically be handled by the server route
            this.showSuccess('Authorization successful! Refreshing...');

            // Refresh the page or update UI
            setTimeout(() => {
                window.location.reload();
            }, 2000);

        } catch (error) {
            console.error('Error handling callback:', error);
            this.showError('Authorization failed');
        }
    }

    /**
     * Get stored credentials
     */
    async getCredentials() {
        try {
            const userId = this.getCurrentUserId();
            const orgId = this.getCurrentOrgId();

            const formData = new FormData();
            formData.append('user_id', userId);
            formData.append('org_id', orgId);

            const response = await fetch(`${this.baseUrl}/credentials`, {
                method: 'POST',
                body: formData
            });

            if (response.status === 404) {
                return null; // No credentials found
            }

            if (!response.ok) {
                throw new Error(`Failed to get credentials: ${response.statusText}`);
            }

            return await response.json();
        } catch (error) {
            console.error('Error getting credentials:', error);
            return null;
        }
    }

    /**
     * Fetch items from HubSpot
     */
    async getItems() {
        try {
            if (!this.isConnected || !this.credentials) {
                throw new Error('Not connected to HubSpot');
            }

            const formData = new FormData();
            formData.append('credentials', JSON.stringify(this.credentials));

            const response = await fetch(`${this.baseUrl}/load`, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                throw new Error(`Failed to fetch items: ${response.statusText}`);
            }

            const data = await response.json();
            console.log('HubSpot items fetched:', data);

            return data.items || [];
        } catch (error) {
            console.error('Error fetching HubSpot items:', error);
            throw error;
        }
    }

    /**
     * Disconnect from HubSpot
     */
    async disconnect() {
        try {
            // Clear stored credentials (you might want to call a backend endpoint)
            this.isConnected = false;
            this.credentials = null;

            // Update UI
            this.updateUI();

            this.showSuccess('Disconnected from HubSpot');
        } catch (error) {
            console.error('Error disconnecting:', error);
            this.showError('Failed to disconnect');
        }
    }

    /**
     * Update the UI based on connection status
     */
    updateUI() {
        const connectButton = document.getElementById('hubspot-connect-btn');
        const disconnectButton = document.getElementById('hubspot-disconnect-btn');
        const status = document.getElementById('hubspot-status');
        const itemsList = document.getElementById('hubspot-items');

        if (connectButton) {
            connectButton.style.display = this.isConnected ? 'none' : 'inline-block';
        }

        if (disconnectButton) {
            disconnectButton.style.display = this.isConnected ? 'inline-block' : 'none';
        }

        if (status) {
            status.textContent = this.isConnected ? 'Connected' : 'Not connected';
            status.className = this.isConnected ? 'status-connected' : 'status-disconnected';
        }

        // Clear items list if disconnected
        if (!this.isConnected && itemsList) {
            itemsList.innerHTML = '';
        }
    }

    /**
     * Render HubSpot items in the UI
     */
    renderItems(items) {
        const itemsList = document.getElementById('hubspot-items');
        if (!itemsList) return;

        itemsList.innerHTML = '';

        if (!items || items.length === 0) {
            itemsList.innerHTML = '<p>No items found</p>';
            return;
        }

        items.forEach(item => {
            const itemElement = document.createElement('div');
            itemElement.className = `hubspot-item item-${item.type}`;

            itemElement.innerHTML = `
                <div class="item-header">
                    <h4>${this.escapeHtml(item.title)}</h4>
                    <span class="item-type">${item.type}</span>
                </div>
                <p class="item-description">${this.escapeHtml(item.description || '')}</p>
                ${item.url ? `<a href="${item.url}" target="_blank" class="item-link">View in HubSpot</a>` : ''}
                <div class="item-metadata">
                    <small>ID: ${item.id}</small>
                </div>
            `;

            itemsList.appendChild(itemElement);
        });
    }

    /**
     * Load and display items
     */
    async loadItems() {
        try {
            this.showLoading('Loading HubSpot items...');
            const items = await this.getItems();
            this.hideLoading();
            this.renderItems(items);
        } catch (error) {
            this.hideLoading();
            this.showError('Failed to load items');
        }
    }

    /**
     * Utility function to get current user ID
     */
    getCurrentUserId() {
        // Replace with actual method to get current user ID
        return localStorage.getItem('userId') || 'test_user';
    }

    /**
     * Utility function to get current organization ID
     */
    getCurrentOrgId() {
        // Replace with actual method to get current org ID
        return localStorage.getItem('orgId') || 'test_org';
    }

    /**
     * Escape HTML to prevent XSS
     */
    escapeHtml(text) {
        const map = {
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        };
        return text ? text.replace(/[&<>"']/g, (m) => map[m]) : '';
    }

    /**
     * Show success message
     */
    showSuccess(message) {
        this.showMessage(message, 'success');
    }

    /**
     * Show error message
     */
    showError(message) {
        this.showMessage(message, 'error');
    }

    /**
     * Show loading state
     */
    showLoading(message = 'Loading...') {
        const loadingElement = document.getElementById('hubspot-loading');
        if (loadingElement) {
            loadingElement.textContent = message;
            loadingElement.style.display = 'block';
        }
    }

    /**
     * Hide loading state
     */
    hideLoading() {
        const loadingElement = document.getElementById('hubspot-loading');
        if (loadingElement) {
            loadingElement.style.display = 'none';
        }
    }

    /**
     * Show message to user
     */
    showMessage(message, type = 'info') {
        // Create or update message element
        let messageElement = document.getElementById('hubspot-message');
        if (!messageElement) {
            messageElement = document.createElement('div');
            messageElement.id = 'hubspot-message';
            messageElement.className = 'integration-message';

            const container = document.getElementById('hubspot-integration');
            if (container) {
                container.insertBefore(messageElement, container.firstChild);
            }
        }

        messageElement.textContent = message;
        messageElement.className = `integration-message message-${type}`;
        messageElement.style.display = 'block';

        // Auto-hide after 5 seconds
        setTimeout(() => {
            messageElement.style.display = 'none';
        }, 5000);
    }
}

// Create global instance
const hubspotIntegration = new HubSpotIntegration();

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    hubspotIntegration.initialize();

    // Check if this is a callback URL
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.has('code') && urlParams.has('state')) {
        hubspotIntegration.handleCallback(urlParams);
    }
});

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = HubSpotIntegration;
}

// Add to global scope for HTML usage
window.hubspotIntegration = hubspotIntegration;