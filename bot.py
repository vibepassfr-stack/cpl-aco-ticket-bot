import discord
from discord.ext import commands
import os
import asyncio
import re

TOKEN = os.environ.get("DISCORD_TOKEN")
TICKET_CATEGORY_NAME = "🎫 TICKET ACO"
MEMBER_ROLE_NAME = "Membre"
ROLE_EMOJI = "🛒"
PAS_PRICE = "10€"
CART_ALL_CHANNEL_ID = 1584963621547413545

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.reactions = True
bot = commands.Bot(command_prefix="!", intents=intents)

URL_REGEX = re.compile(r'https?://\S+')


def hide_links(text):
    return URL_REGEX.sub('[lien masqué]', text)


def extract_links(text):
    return URL_REGEX.findall(text)


class TicketButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="📩 Ouvrir un ticket", style=discord.ButtonStyle.green, custom_id="open_ticket")
    async def open_ticket(self, interaction, button):
        guild = interaction.guild
        for channel in guild.text_channels:
            if channel.name == f"ticket-{interaction.user.name.lower().replace(' ', '-')}":
                await interaction.response.send_message(f"❌ Tu as déjà un ticket ouvert : {channel.mention}", ephemeral=True)
                return
        category = discord.utils.get(guild.categories, name=TICKET_CATEGORY_NAME)
        if not category:
            category = await guild.create_category(TICKET_CATEGORY_NAME)
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True),
        }
        admin_role = discord.utils.get(guild.roles, name="ADMIN")
        if admin_role:
            overwrites[admin_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
        ticket_channel = await category.create_text_channel(name=f"ticket-{interaction.user.name.lower()}", overwrites=overwrites)
        embed = discord.Embed(title="🎟️ Ticket ouvert", description=f"Bienvenue {interaction.user.mention} !\n\nDécris ta demande ici, un membre du staff te répondra.\n\nClique sur 🔒 pour fermer le ticket.", color=discord.Color.green())
        embed.set_footer(text="CPL ACO - Ticket System")
        await ticket_channel.send(embed=embed, view=CloseTicketButton())
        await interaction.response.send_message(f"✅ Ticket créé : {ticket_channel.mention}", ephemeral=True)


class CloseTicketButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🔒 Fermer le ticket", style=discord.ButtonStyle.red, custom_id="close_ticket")
    async def close_ticket(self, interaction, button):
        embed = discord.Embed(title="🔒 Ticket fermé", description=f"Ticket fermé par {interaction.user.mention}.\nCe salon sera supprimé dans 5 secondes.", color=discord.Color.red())
        await interaction.response.send_message(embed=embed)
        await asyncio.sleep(5)
        await interaction.channel.delete()


class ClaimCartButton(discord.ui.View):
    def __init__(self, original_content="", original_embeds_data=None):
        super().__init__(timeout=None)
        self.original_content = original_content
        self.original_embeds_data = original_embeds_data or []

    @discord.ui.button(label="🛒 Claim Cart", style=discord.ButtonStyle.green, custom_id="claim_cart")
    async def claim_cart(self, interaction, button):
        guild = interaction.guild
        category = discord.utils.get(guild.categories, name=TICKET_CATEGORY_NAME)
        if not category:
            category = await guild.create_category(TICKET_CATEGORY_NAME)
        for channel in guild.text_channels:
            if channel.name == f"claim-{interaction.user.name.lower().replace(' ', '-')}":
                await interaction.response.send_message(f"❌ Tu as déjà un claim ouvert : {channel.mention}", ephemeral=True)
                return
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True),
        }
        admin_role = discord.utils.get(guild.roles, name="ADMIN")
        if admin_role:
            overwrites[admin_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
        claim_channel = await category.create_text_channel(name=f"claim-{interaction.user.name.lower()}", overwrites=overwrites)
        full_info = self.original_content
        all_links = extract_links(full_info)
        for emb_data in self.original_embeds_data:
            all_links.extend(extract_links(emb_data))
            full_info += "\n" + emb_data
        links_text = "\n".join(all_links) if all_links else "Aucun lien"
        embed = discord.Embed(title="🛒 Cart Claim", description=f"**Claim par :** {interaction.user.mention}\n\n**Panier :**\n{full_info}\n\n**Liens :**\n{links_text}\n\n**PAS (commission) : {PAS_PRICE} par place**\n\nUn admin va te contacter pour finaliser.", color=discord.Color.gold())
        embed.set_footer(text="CPL ACO - Claim System")
        await claim_channel.send(embed=embed, view=CloseTicketButton())
        button.disabled = True
        button.label = f"Claimed par {interaction.user.name}"
        button.style = discord.ButtonStyle.gray
        await interaction.message.edit(view=self)
        await interaction.response.send_message(f"✅ Cart claim ouvert : {claim_channel.mention}", ephemeral=True)


@bot.event
async def on_ready():
    bot.add_view(TicketButton())
    bot.add_view(CloseTicketButton())
    bot.add_view(ClaimCartButton())
    print(f"Bot connecté en tant que {bot.user}")


@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
    if message.channel.id == CART_ALL_CHANNEL_ID and (message.webhook_id or message.author.bot):
        original_content = message.content or ""
        embeds_data = []
        for emb in message.embeds:
            txt = ""
            if emb.title:
                txt += emb.title + "\n"
            if emb.description:
                txt += emb.description + "\n"
            for field in emb.fields:
                txt += f"{field.name}: {field.value}\n"
            embeds_data.append(txt)
        safe_content = hide_links(original_content)
        safe_embeds = [hide_links(e) for e in embeds_data]
        cart_summary = safe_content
        for se in safe_embeds:
            if se.strip():
                cart_summary += "\n" + se
        if not cart_summary.strip():
            cart_summary = "Nouveau panier disponible"
        embed = discord.Embed(title="🛒 Nouveau Panier Disponible", description=f"{cart_summary}\n\n**PAS : {PAS_PRICE} par place**\n\nClique sur le bouton pour claim ce cart !", color=discord.Color.green())
        embed.set_footer(text="CPL ACO")
        view = ClaimCartButton(original_content=original_content, original_embeds_data=embeds_data)
        await message.reply(embed=embed, view=view)
        return
    await bot.process_commands(message)


@bot.command(name="ticket")
@commands.has_permissions(administrator=True)
async def setup_ticket(ctx):
    embed = discord.Embed(title="🎫 Système de Tickets - CPL ACO", description="Besoin d'aide ? Clique sur le bouton ci-dessous pour ouvrir un ticket privé.\n\nUn membre du staff te répondra dès que possible.", color=discord.Color.blue())
    embed.set_footer(text="CPL ACO")
    await ctx.message.delete()
    await ctx.send(embed=embed, view=TicketButton())


@bot.command(name="roles")
@commands.has_permissions(administrator=True)
async def setup_roles(ctx):
    embed = discord.Embed(title="👑 Sélection des rôles", description=f"Veuillez choisir votre rôle :\n\n{ROLE_EMOJI} — **CART**\n\nClique sur l'emoji pour obtenir le rôle • Reclique pour le retirer", color=discord.Color.purple())
    embed.set_footer(text="CPL ACO")
    await ctx.message.delete()
    msg = await ctx.send(embed=embed)
    await msg.add_reaction(ROLE_EMOJI)


@bot.command(name="setpas")
@commands.has_permissions(administrator=True)
async def set_pas(ctx, *, price: str):
    global PAS_PRICE
    PAS_PRICE = price
    await ctx.send(f"✅ PAS mis à jour : **{PAS_PRICE}** par place")


@bot.event
async def on_raw_reaction_add(payload):
    if payload.member.bot:
        return
    if str(payload.emoji) == ROLE_EMOJI:
        guild = bot.get_guild(payload.guild_id)
        role = discord.utils.get(guild.roles, name=MEMBER_ROLE_NAME)
        if role:
            await payload.member.add_roles(role)


@bot.event
async def on_raw_reaction_remove(payload):
    guild = bot.get_guild(payload.guild_id)
    member = await guild.fetch_member(payload.user_id)
    if member.bot:
        return
    if str(payload.emoji) == ROLE_EMOJI:
        role = discord.utils.get(guild.roles, name=MEMBER_ROLE_NAME)
        if role:
            await member.remove_roles(role)


bot.run(TOKEN)
