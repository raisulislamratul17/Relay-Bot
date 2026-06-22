from __future__ import annotations

import asyncio
import socket
import ssl
from typing import Optional

import aiohttp
import discord
from discord.ext import commands

from bot.shared.embed_utils import base_embed, error_embed
from config import Config


class OSINT(commands.Cog, name="OSINT"):
    def __init__(self, bot):
        self.bot = bot
        self._ratelimit: dict[int, float] = {}

    def _check_rate(self, user_id: int) -> bool:
        now = asyncio.get_event_loop().time()
        last = self._ratelimit.get(user_id, 0)
        if now - last < Config.Limits.osint_rate_window / Config.Limits.osint_rate_limit:
            return False
        self._ratelimit[user_id] = now
        return True

    @commands.hybrid_group(name="domain", invoke_without_command=True)
    async def domain(self, ctx: commands.Context):
        await ctx.reply(embed=error_embed("Subcommands: lookup, dns, ip, ssl, availability"), ephemeral=True)

    @domain.hybrid_command(name="lookup")
    async def domain_lookup(self, ctx: commands.Context, domain: str):
        if not self._check_rate(ctx.author.id):
            await ctx.reply(embed=error_embed("Rate limited. Wait a moment."), ephemeral=True)
            return
        try:
            info = socket.gethostbyname_ex(domain)
            embed = base_embed(f"WHOIS Lookup: {domain}")
            embed.add_field(name="IP", value=info[2][0] if info[2] else "Unknown")
            embed.add_field(name="Aliases", value=", ".join(info[0:1]) or "None")
            await ctx.reply(embed=embed)
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Lookup failed: {e}"), ephemeral=True)

    @domain.hybrid_command(name="dns")
    async def domain_dns(self, ctx: commands.Context, domain: str):
        if not self._check_rate(ctx.author.id):
            await ctx.reply(embed=error_embed("Rate limited."), ephemeral=True)
            return
        try:
            ip = socket.gethostbyname(domain)
            embed = base_embed(f"DNS: {domain}")
            embed.add_field(name="IPv4", value=ip)
            await ctx.reply(embed=embed)
        except Exception as e:
            await ctx.reply(embed=error_embed(f"DNS failed: {e}"), ephemeral=True)

    @domain.hybrid_command(name="ip")
    async def domain_ip(self, ctx: commands.Context, domain: str):
        if not self._check_rate(ctx.author.id):
            await ctx.reply(embed=error_embed("Rate limited."), ephemeral=True)
            return
        try:
            ip = socket.gethostbyname(domain)
            await ctx.reply(embed=base_embed(f"IP: {domain}", f"```{ip}```"))
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Failed: {e}"), ephemeral=True)

    @domain.hybrid_command(name="ssl")
    async def domain_ssl(self, ctx: commands.Context, domain: str):
        if not self._check_rate(ctx.author.id):
            await ctx.reply(embed=error_embed("Rate limited."), ephemeral=True)
            return
        try:
            ctx_ssl = ssl.create_default_context()
            async with self.bot.session.get(f"https://{domain}") as resp:
                cert = resp.connection.transport.get_extra_info("ssl_object")
                if cert:
                    cert_info = cert.getpeercert()
                    embed = base_embed(f"SSL: {domain}")
                    embed.add_field(name="Issuer", value=str(cert_info.get("issuer", [("Unknown",)])))
                    embed.add_field(name="Expiry", value=str(cert_info.get("notAfter", "Unknown")))
                    await ctx.reply(embed=embed)
                else:
                    await ctx.reply(embed=error_embed("No SSL certificate."), ephemeral=True)
        except Exception as e:
            await ctx.reply(embed=error_embed(f"SSL check failed: {e}"), ephemeral=True)

    @domain.hybrid_command(name="availability")
    async def domain_availability(self, ctx: commands.Context, domain: str):
        if not self._check_rate(ctx.author.id):
            await ctx.reply(embed=error_embed("Rate limited."), ephemeral=True)
            return
        try:
            socket.gethostbyname(domain)
            await ctx.reply(embed=base_embed(f"Availability: {domain}", "Domain is **registered**."))
        except socket.gaierror:
            await ctx.reply(embed=base_embed(f"Availability: {domain}", "Domain may be **available**."))

    @commands.hybrid_group(name="ip", invoke_without_command=True)
    async def ip_cmd(self, ctx: commands.Context):
        await ctx.reply(embed=error_embed("Subcommands: lookup, whois, asn, ptr, ping, ports"), ephemeral=True)

    @ip_cmd.hybrid_command(name="lookup")
    async def ip_lookup(self, ctx: commands.Context, address: str):
        if not self._check_rate(ctx.author.id):
            await ctx.reply(embed=error_embed("Rate limited."), ephemeral=True)
            return
        try:
            hostname, _, ips = socket.gethostbyname_ex(address)
            embed = base_embed(f"IP Lookup: {address}")
            embed.add_field(name="Hostname", value=hostname or "None")
            embed.add_field(name="IP", value=ips[0] if ips else address)
            await ctx.reply(embed=embed)
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Failed: {e}"), ephemeral=True)

    @ip_cmd.hybrid_command(name="whois")
    async def ip_whois(self, ctx: commands.Context, address: str):
        if not self._check_rate(ctx.author.id):
            await ctx.reply(embed=error_embed("Rate limited."), ephemeral=True)
            return
        try:
            async with self.bot.session.get(f"https://rdap.db.ripe.net/ip/{address}") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    embed = base_embed(f"RDAP: {address}")
                    embed.add_field(name="Org", value=data.get("name", "Unknown"))
                    embed.add_field(name="Country", value=data.get("country", "Unknown"))
                    await ctx.reply(embed=embed)
                else:
                    await ctx.reply(embed=error_embed("RDAP lookup failed."), ephemeral=True)
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Failed: {e}"), ephemeral=True)

    @ip_cmd.hybrid_command(name="asn")
    async def ip_asn(self, ctx: commands.Context, address: str):
        if not self._check_rate(ctx.author.id):
            await ctx.reply(embed=error_embed("Rate limited."), ephemeral=True)
            return
        try:
            async with self.bot.session.get(f"https://rdap.db.ripe.net/ip/{address}") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    entities = data.get("entities", [])
                    asn = "Unknown"
                    for e in entities:
                        if "handle" in e and e["handle"].startswith("AS"):
                            asn = e["handle"]
                            break
                    await ctx.reply(embed=base_embed(f"ASN: {address}", f"ASN: {asn}"))
                else:
                    await ctx.reply(embed=error_embed("ASN lookup failed."), ephemeral=True)
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Failed: {e}"), ephemeral=True)

    @ip_cmd.hybrid_command(name="ping")
    async def ip_ping(self, ctx: commands.Context, address: str):
        if not self._check_rate(ctx.author.id):
            await ctx.reply(embed=error_embed("Rate limited."), ephemeral=True)
            return
        try:
            import subprocess, platform as pf
            param = "-n" if pf.system().lower() == "windows" else "-c"
            proc = await asyncio.create_subprocess_exec(
                "ping", param, "4", address,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            output = stdout.decode("utf-8", errors="ignore")[:1500]
            await ctx.reply(embed=base_embed(f"Ping: {address}", f"```{output}```"))
        except Exception as e:
            await ctx.reply(embed=error_embed(f"Failed: {e}"), ephemeral=True)

    @ip_cmd.hybrid_command(name="ports")
    async def ip_ports(self, ctx: commands.Context, address: str):
        if not self._check_rate(ctx.author.id):
            await ctx.reply(embed=error_embed("Rate limited."), ephemeral=True)
            return
        common_ports = [21, 22, 25, 53, 80, 110, 143, 443, 445, 993, 995, 1433, 1521, 2049, 3306, 3389, 5432, 5900, 6379, 8080, 8443]
        open_ports = []
        async def _check(port):
            try:
                _, writer = await asyncio.wait_for(asyncio.open_connection(address, port), timeout=2)
                writer.close()
                return port
            except:
                return None
        tasks = [_check(p) for p in common_ports]
        results = await asyncio.gather(*tasks)
        open_ports = [r for r in results if r]
        if open_ports:
            embed = base_embed(f"Open Ports: {address}", "```\n" + "\n".join(str(p) for p in open_ports) + "```")
        else:
            embed = base_embed(f"Open Ports: {address}", "No common ports open.")
        await ctx.reply(embed=embed)


async def setup(bot):
    await bot.add_cog(OSINT(bot))
