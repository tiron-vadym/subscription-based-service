function formatFastApiDetail(detail) {
    if (detail == null) return 'Request failed';
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
        return detail
            .map((item) => (typeof item === 'object' && item !== null ? item.msg ?? JSON.stringify(item) : String(item)))
            .join('; ');
    }
    if (typeof detail === 'object') return detail.msg ?? JSON.stringify(detail);
    return String(detail);
}

async function apiJson(url, method, payload) {
    const response = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: payload ? JSON.stringify(payload) : undefined,
    });

    let data = {};
    try {
        data = await response.json();
    } catch {
        /* empty or non-JSON body */
    }
    if (!response.ok) {
        throw new Error(formatFastApiDetail(data.detail));
    }

    return data;
}

window.buyTier = async function buyTier(tierId, period) {
    try {
        const data = await apiJson('/api/v1/subscriptions/checkout', 'POST', { tier_id: tierId, period });
        if (data.checkout_url) {
            window.location.assign(data.checkout_url);
            return;
        }
        alert(`Checkout created: ${data.checkout_session_id}`);
        window.location.reload();
    } catch (error) {
        alert(error.message);
    }
};

window.changeTier = async function changeTier(newTierId) {
    const currentId = window.__BOOTSTRAP__?.current_subscription?.id;
    if (!currentId) {
        alert('Create a subscription first.');
        return;
    }
    const status = window.__BOOTSTRAP__?.current_subscription?.status;
    const providerSubscriptionId = window.__BOOTSTRAP__?.current_subscription?.provider_subscription_id;
    if (status !== 'active' || !providerSubscriptionId) {
        alert('Your subscription is still being activated. Please wait a moment and refresh the page.');
        return;
    }

    try {
        await apiJson(`/api/v1/subscriptions/${currentId}/change`, 'POST', { new_tier_id: newTierId });
        window.location.reload();
    } catch (error) {
        alert(error.message);
    }
};

window.cancelCurrent = async function cancelCurrent(subscriptionId) {
    try {
        await apiJson(`/api/v1/subscriptions/${subscriptionId}/cancel`, 'POST');
        window.location.reload();
    } catch (error) {
        alert(error.message);
    }
};
