#!/bin/sh
# Peran dari env ROLE: switch menjalankan OVS userspace, host hanya menunggu.
if [ "$ROLE" = "switch" ]; then
  mkdir -p /var/run/openvswitch /etc/openvswitch
  [ -f /etc/openvswitch/conf.db ] || ovsdb-tool create /etc/openvswitch/conf.db /usr/share/openvswitch/vswitch.ovsschema
  ovsdb-server --remote=punix:/var/run/openvswitch/db.sock --pidfile --detach --log-file=/var/log/ovsdb.log
  ovs-vsctl --no-wait init
  ovs-vswitchd --pidfile --detach --log-file=/var/log/vswitchd.log
fi
exec tail -f /dev/null
