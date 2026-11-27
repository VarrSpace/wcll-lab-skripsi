# Node demo GNS3: OVS userspace + generator UDP. Hanya untuk demo, bukan lingkungan penelitian.
# Dibangun dari lapisan dasar yang berisi apk add openvswitch iproute2 iputils ethtool (Alpine 3.20).
FROM wcll-demo:base
COPY start-node.sh /usr/local/bin/start-node.sh
COPY udpgen /usr/local/bin/udpgen
RUN chmod +x /usr/local/bin/start-node.sh /usr/local/bin/udpgen
CMD ["/usr/local/bin/start-node.sh"]
