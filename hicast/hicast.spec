Name:           hicast
Version:        0.7.3
Release:        1%{?dist}
Summary:        Screen mirroring to Hisense / EShare receivers

License:        MIT
URL:            https://github.com/gaybullayevumid/hicast
Source0:        https://github.com/gaybullayevumid/hicast/archive/refs/tags/v%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  desktop-file-utils

Requires:       python3 >= 3.10
Requires:       python3-gobject
Requires:       python3-gstreamer1
Requires:       gtk4
Requires:       libadwaita
Requires:       gstreamer1
Requires:       gstreamer1-plugins-base
Requires:       gstreamer1-plugins-good
Requires:       gstreamer1-plugins-bad-free
Requires:       gstreamer1-plugins-ugly
Requires:       pipewire-gstreamer
Requires:       fdk-aac-free
Requires:       xdg-desktop-portal

Recommends:     xdg-desktop-portal-gtk
Recommends:     pulseaudio-utils

%description
hicast mirrors a Linux desktop, including video and system audio, to Hisense
smart boards and TVs running the Hi投屏 / EShare receiver. It provides a
GTK4/libadwaita interface and command-line operation.

Video streaming requires the GStreamer x264 encoder (x264enc). On Fedora,
the required GStreamer Ugly Plugins package is provided by the RPM Fusion
Free repository, which must be enabled before installing hicast. Package
availability and names may vary on other RPM-based distributions.

%prep
%autosetup -n screen-share-%{version}   # might change to hicast-%{version} due to the new repo name

%build
# Pure Python application; no compilation step is required.

%install
install -d %{buildroot}%{_bindir}
install -d %{buildroot}%{_datadir}/hicast
install -d %{buildroot}%{_datadir}/applications
install -d %{buildroot}%{_datadir}/icons/hicolor/scalable/apps

# Python application package
cp -a hicast/hicast %{buildroot}%{_datadir}/hicast/
find %{buildroot}%{_datadir}/hicast -type d -name __pycache__ -prune -exec rm -rf {} +

# Optional local test receiver
if [ -f hicast/tools/fake_receiver.py ]; then
    install -pm 0644 hicast/tools/fake_receiver.py \
        %{buildroot}%{_datadir}/hicast/fake_receiver.py
fi

# Command-line launcher
cat > %{buildroot}%{_bindir}/hicast <<'EOF'
#!/bin/sh
exec env PYTHONPATH="%{_datadir}/hicast${PYTHONPATH:+:$PYTHONPATH}" \
    python3 -m hicast "$@"
EOF
chmod 0755 %{buildroot}%{_bindir}/hicast

# Desktop launcher and icon
sed 's|^Exec=hicast|Exec=%{_bindir}/hicast|' \
    hicast/data/hicast.desktop \
    > %{buildroot}%{_datadir}/applications/hicast.desktop

install -pm 0644 hicast/hicast/icons/hicast.svg \
    %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/hicast.svg

%files
%license LICENSE
%{_bindir}/hicast
%{_datadir}/hicast/
%{_datadir}/applications/hicast.desktop
%{_datadir}/icons/hicolor/scalable/apps/hicast.svg
%doc hicast/README.md

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/hicast.desktop

%changelog
* Sat Dec 26 2026 AlphaX2 <alphax2-dev@mailbox.org> - 0.7.3-1
- corrected dependencies and add check
- added information about RPM FUSION dependencies (x264 encoding)
