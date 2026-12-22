"""Independent SVG paint layers in original 512-unit atlas coordinates."""
def paint_shell():
    defs="""<defs>
    <linearGradient id="redShell" x1="0" y1="0" x2="0" y2="1">
    <stop stop-color="#650e17"/><stop offset=".28" stop-color="#941a22"/><stop offset=".48" stop-color="#9e1d25"/><stop offset=".83" stop-color="#86131b"/><stop offset="1" stop-color="#510910"/></linearGradient>
    <linearGradient id="throat"><stop stop-color="#9b9a95"/><stop offset=".32" stop-color="#3b424a"/><stop offset=".83" stop-color="#171b24"/><stop offset="1" stop-color="#080b10"/></linearGradient>
    <linearGradient id="anodized" x1="0" y1="0" x2="0" y2="1">
    <stop stop-color="#171922"/><stop offset=".28" stop-color="#43434b"/><stop offset=".65" stop-color="#22232a"/><stop offset="1" stop-color="#040611"/></linearGradient>
    </defs>"""
    parts=[defs]
    for n,y in enumerate([304,340]):
        parts.append(f'<g id="wingtip_pod_{n}" transform="translate(0 {y})">')
        parts.append("""<path d="M4 0Q9-6 27-10L48-14Q64-16 89-17.3L120-12.8V13L90 17.3L49 14L22 9Q8 5 4 0Z" fill="url(#redShell)"/>
        <path d="M102-14.5L120-12.8V13L102 15Z" fill="#730d19" opacity=".75"/>
        <path d="M117.8-12.8V13.6H120V-13Z" fill="#24232a"/>
        <path d="M97-16V16" stroke="#e6a149" stroke-width="1.3"/>
        <path d="M99-16V16" stroke="#f3d8bd" stroke-width=".24"/>
        <path d="M93-16V-10L91-8V8L93 10V16M115-14V14M46-13L53-10H79L83-12L88-12M46 13L53 10H79L83 12H88" fill="none" stroke="#3b0d14" stroke-width=".28"/>
        <rect x="103" y="-1.85" width="6" height="3.7" rx=".8" fill="#300e15" stroke="#bf4344" stroke-width=".24"/>
        <rect x="103.65" y="-1.23" width="4.7" height="2.46" rx=".48" fill="#15161d"/>
        <path fill="none" stroke="#c4c6c2" stroke-width=".36" d="M104.4-.7h1.2m1 0h1.2M104.4.7h1.2m1 0h1.2"/>""")
        if n==0:
            parts.append("""<path d="M14 0L25-2.8H32L35 0L32 2.8H25Z" fill="#3d0b0f" stroke="#a43638" stroke-width=".25"/>
            <path d="M16 0L26-2.05H31.7L34 0L31.7 2.05H26Z" fill="url(#anodized)"/>
            <path d="M58-2.5H82L85 0L82 2.5H58L54 0Z" fill="#81131c" stroke="#57121a" stroke-width=".23"/>
            <path d="M63-1.9h7M63 1.9h7" stroke="#c4403c" stroke-width=".16"/>""")
        else:
            parts.append("""<path d="M4 0Q14-8.6 43-10L48-7V7L43 10Q14 8.6 4 0Z" fill="#cfcecb"/>
            <path d="M9 0Q17-6.9 40-8L45-6V6L40 8Q17 6.9 9 0Z" fill="url(#throat)"/>
            <path d="M43-8L46-6V6L43 8" stroke="#f3ede0" stroke-width=".4" fill="none"/>
            <path d="M52 0L58-2H85L90 0L85 2H58Z" fill="#4b0a12"/>""")
        for x in (56,57.1,58.2,59.3,60.4,61.5):
            parts.append(f'<path d="M{x} -8.5l-.64 2.1M{x} 8.5l-.64-2.1" stroke="#46131a" stroke-width=".57"/>')
        for x in (50,76,87,93,112):
            for y0 in (-9,9):
                parts.append(f'<circle cx="{x}" cy="{y0}" r=".29" fill="#420f16" stroke="#d4695a" stroke-width=".07"/>')
        for v in (-1,1):
            parts.append(f'<g transform="scale(1 {v})"><path d="M102 6l.96-1.54.96 1.54Z" stroke="#e1b082" stroke-width=".17" fill="none"/><path d="M105 4.8h4.5m-4.5.55h3.4m-3.4.48h4.5" stroke="#dab6a6" stroke-width=".19"/></g>')
        parts.append('</g>')
    parts.append('<g id="variable_nozzle"><rect x="15.3" y="355.7" width="34.5" height="18.8" rx="3" fill="url(#anodized)"/><path d="M16 359h33M16 371h33M18 357v16M47 357v16" stroke="#070910" stroke-width=".56"/><path d="M18 360L44 361.2L48 365L44 368.8L18 370Z" fill="#252934" stroke="#4c5057" stroke-width=".24"/></g>')
    return ''.join(parts)
def enamel(match):
    r,g,b=bytes.fromhex(match.group()[1:])
    # Consolidate compression noise into common paint pigments.
    if r>1.65*g+12 and r>1.65*b+10 and r>58:
        r=int(139+(r-125)*.42);g=int(22+(g-24)*.3);b=int(30+(b-24)*.3)
    elif min(r,g,b)>105 and max(r,g,b)-min(r,g,b)<54:
        k=int(188+(r-175)*.44)
        r,g,b=k+3,k+3,k+2
    return '#%02x%02x%02x'%(r,g,b)