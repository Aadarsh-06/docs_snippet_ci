<?php
require __DIR__ . '/verify_webhook.php';
$i = json_decode(file_get_contents('php://stdin'), true);
try {
    verifyCashfreeWebhook(base64_decode($i['body_b64']), $i['timestamp'], $i['signature'], $i['secret']);
} catch (UnexpectedValueException $e) {
    exit(1);
}
