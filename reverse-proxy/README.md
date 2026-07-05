# DAB reverse proxy (nginx, TLS via internal CA)

Terminates HTTPS on `:443` with a certificate signed by your internal CA, and
proxies to the Data API Builder instance (default `http://localhost:5000`).

## 1. Generate the key + CSR

```bash
cp san.cnf.example san.cnf
# edit san.cnf: set CN and subjectAltName (DNS/IP) to match how clients
# will reach this server — most CAs/clients reject certs without a
# matching SAN entry.

./generate-csr.sh
```

This creates:
- `certs/dab.key` — private key, keep it on this host only.
- `certs/dab.csr` — submit this to your internal CA.

## 2. Get the CSR signed

Submit `certs/dab.csr` to your internal CA. You should get back:
- the signed leaf certificate (e.g. `dab.crt`)
- optionally an intermediate/chain certificate

nginx needs the leaf + intermediate concatenated into one file:

```bash
cat dab.crt intermediate.crt > certs/fullchain.crt
# if the CA gave you only a leaf cert with no separate intermediate:
cp dab.crt certs/fullchain.crt
```

End state, `certs/` should contain exactly:
```
certs/dab.key
certs/fullchain.crt
```

## 3. Build the image

```bash
docker build -t dab-reverse-proxy .
```

## 4. Run it

By default the proxy targets `host.docker.internal:5000` (the Docker host).
Override `DAB_UPSTREAM` with `-e` if DAB runs elsewhere.

```bash
docker run -d \
  --name dab-reverse-proxy \
  --restart unless-stopped \
  -p 80:80 -p 443:443 \
  -e DAB_UPSTREAM=host.docker.internal:5000 \
  --add-host host.docker.internal:host-gateway \
  -v "$(pwd)/certs:/etc/nginx/certs:ro" \
  dab-reverse-proxy
```

PowerShell equivalent:

```powershell
docker run -d `
  --name dab-reverse-proxy `
  --restart unless-stopped `
  -p 80:80 -p 443:443 `
  -e DAB_UPSTREAM=host.docker.internal:5000 `
  --add-host host.docker.internal:host-gateway `
  -v "${PWD}\certs:/etc/nginx/certs:ro" `
  dab-reverse-proxy
```

`--add-host host.docker.internal:host-gateway` is required here since Compose
isn't managing `extra_hosts` for you anymore — without it, only Docker
Desktop resolves `host.docker.internal` automatically.

## 5. Verify

```bash
curl -v https://<hostname-from-SAN>/api/Todo
```

No `-k` needed once the client machine trusts your internal CA's root.
