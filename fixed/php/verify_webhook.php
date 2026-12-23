<?php

/**
 * Returns the decoded event, or throws if the signature is wrong.
 * $rawBody must come straight from file_get_contents('php://input').
 */
function verifyCashfreeWebhook(string $rawBody, string $timestamp, string $signature, string $secret): array
{
    $expected = base64_encode(hash_hmac('sha256', $timestamp . $rawBody, $secret, true));
    if (!hash_equals($expected, $signature)) {
        throw new UnexpectedValueException('Webhook signature does not match');
    }
    return json_decode($rawBody, true, 512, JSON_THROW_ON_ERROR);
}
