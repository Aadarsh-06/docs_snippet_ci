package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"os"
)

var ErrSignature = errors.New("webhook signature does not match")

// VerifyCashfreeWebhook returns the parsed event, or ErrSignature.
// rawBody must be the exact bytes read from the request.
func VerifyCashfreeWebhook(rawBody []byte, timestamp, signature, secret string) (map[string]any, error) {
	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write([]byte(timestamp))
	mac.Write(rawBody)
	expected := base64.StdEncoding.EncodeToString(mac.Sum(nil))
	if !hmac.Equal([]byte(expected), []byte(signature)) {
		return nil, ErrSignature
	}
	var event map[string]any
	err := json.Unmarshal(rawBody, &event)
	return event, err
}

func main() {
	var in struct {
		Secret, Timestamp, Signature string
		Body                         []byte `json:"body_b64"`
	}
	if err := json.NewDecoder(os.Stdin).Decode(&in); err != nil {
		os.Exit(2)
	}
	_, err := VerifyCashfreeWebhook(in.Body, in.Timestamp, in.Signature, in.Secret)
	if errors.Is(err, ErrSignature) {
		os.Exit(1)
	} else if err != nil {
		os.Exit(2)
	}
}
