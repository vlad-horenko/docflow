# Образ «віртуальної машини» для локального середовища: чиста Ubuntu Server
# із systemd та sshd — той самий стан, у якому хмарний провайдер видає нову ВМ.
# Усе інше (Docker, firewall, користувачі групи docker) налаштовує Ansible.
ARG UBUNTU_VERSION=24.04
FROM ubuntu:${UBUNTU_VERSION}

ENV DEBIAN_FRONTEND=noninteractive

# hadolint ignore=DL3008
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      systemd systemd-sysv dbus openssh-server sudo python3 python3-apt ca-certificates iproute2 \
 && rm -rf /var/lib/apt/lists/* \
 # У «справжній» ВМ служби після встановлення пакетів запускаються автоматично.
 && rm -f /usr/sbin/policy-rc.d \
 # Стандартний користувач хмарного образу: вхід лише за ключем, sudo без пароля.
 && useradd --create-home --shell /bin/bash deploy \
 && echo 'deploy ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/90-deploy \
 && chmod 0440 /etc/sudoers.d/90-deploy \
 && install -d -m 0700 -o deploy -g deploy /home/deploy/.ssh \
 && systemctl enable ssh

EXPOSE 22
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
