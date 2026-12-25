#!/bin/sh
# Install the egress ledger (Squid) and apt cache (apt-cacher-ng) from this
# directory. Idempotent; keeps one backup of each replaced system file.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
backup() { [ -e "$1" ] && [ ! -e "$1.pre-ragbaz" ] && cp -p "$1" "$1.pre-ragbaz" || true; }

backup /etc/squid/squid.conf
install -m 0644 "$here/squid.conf" /etc/squid/squid.conf
squid -k parse -f /etc/squid/squid.conf 2>&1 | grep -E 'FATAL|ERROR' && exit 1 || true
# The ledger must outlive daily rotation for week-long measurement.
backup /etc/logrotate.d/squid
sed -i 's/^\trotate 2$/\trotate 60/' /etc/logrotate.d/squid
mkdir -p /etc/systemd/system/squid.service.d /etc/systemd/system/apt-cacher-ng.service.d
for unit in squid apt-cacher-ng; do
  # Both bind 172.17.0.1, which exists only once Docker has created docker0.
  printf '[Unit]\nAfter=docker.service\nWants=docker.service\n\n[Service]\nRestart=on-failure\nRestartSec=10\n' \
    > /etc/systemd/system/$unit.service.d/ragbaz.conf
done

backup /etc/apt-cacher-ng/acng.conf
sed -i '/^# >>> ragbaz/,/^# <<< ragbaz/d' /etc/apt-cacher-ng/acng.conf
{ echo '# >>> ragbaz'; cat "$here/acng.conf"; echo '# <<< ragbaz'; } >> /etc/apt-cacher-ng/acng.conf
install -d -o apt-cacher-ng -g apt-cacher-ng -m 0755 /srv/cache/apt-cacher-ng

install -D -m 0755 "$here/apt-proxy-detect" /usr/local/lib/ragbaz/apt-proxy-detect
printf 'Acquire::http::Proxy-Auto-Detect "/usr/local/lib/ragbaz/apt-proxy-detect";\nAcquire::https::Proxy-Auto-Detect "/usr/local/lib/ragbaz/apt-proxy-detect";\n' \
  > /etc/apt/apt.conf.d/01ragbaz-proxy
install -m 0644 "$here/apt-bandwidth.conf" /etc/apt/apt.conf.d/02ragbaz-bandwidth

systemctl daemon-reload
systemctl enable --now squid apt-cacher-ng
systemctl restart squid apt-cacher-ng

# The ledger is read unprivileged by `forge egress report` (group adm).
setfacl -m g:adm:rx /var/log/squid
setfacl -d -m g:adm:r /var/log/squid
setfacl -m g:adm:r /var/log/squid/ragbaz-egress.log* 2>/dev/null || true
